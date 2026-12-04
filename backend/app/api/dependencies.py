"""
Unified session lifecycle, authentication & ownership dependencies — Phase 5 & 6.

Features:
  - Extracts opaque session IDs from `X-Session-ID` header or `qubitlab_session_id` cookie.
  - Validates session TTL expiration & explicit server-side revocation (`user_sessions` table).
  - Enforces strict ownership (`403 Forbidden` REST / `1008` WebSocket) for owned projects,
    circuits, agent executions, approval requests, and exports while remaining backwards
    compatible with anonymous Phase 1–4 requests unless session credentials were revoked.
"""

from __future__ import annotations

from datetime import datetime, timezone
import uuid
from typing import Optional

from fastapi import HTTPException, Request, WebSocket
from sqlalchemy.orm import Session

from app.config import Settings, settings
from app.core.agent.providers import ProviderFactory
from app.db import repositories
from app.db.models import (
    AgentApprovalRequestModel,
    AgentExecutionModel,
    CircuitModel,
    ProjectModel,
)

SESSION_COOKIE_NAME = "qubitlab_session_id"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def extract_presented_session_id(request: Request) -> Optional[str]:
    """Return explicit session identifier from X-Session-ID header or session cookie."""
    header_val = request.headers.get("x-session-id")
    if header_val and header_val.strip():
        return header_val.strip()[:128]
    cookie_val = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_val and cookie_val.strip():
        return cookie_val.strip()[:128]
    return None


def resolve_session_id(request: Request) -> str:
    """Resolve explicit session identifier or fall back to 'default'."""
    return extract_presented_session_id(request) or "default"


def extract_ws_session_id(websocket: WebSocket) -> Optional[str]:
    """Resolve optional session identifier from WebSocket headers, query, or cookies."""
    header_val = websocket.headers.get("x-session-id")
    if header_val and header_val.strip():
        return header_val.strip()[:128]
    query_val = websocket.query_params.get("session_id")
    if query_val and query_val.strip():
        return query_val.strip()[:128]
    cookie_val = websocket.cookies.get(SESSION_COOKIE_NAME)
    if cookie_val and cookie_val.strip():
        return cookie_val.strip()[:128]
    return None


def generate_session_id() -> str:
    """Generate a new opaque session identifier."""
    return f"sess_{uuid.uuid4().hex}"


def validate_session_lifecycle(db: Session, session_id: Optional[str]) -> None:
    """
    Verify server-side expiration and revocation when a session exists in `user_sessions`.
    Raises 401 Unauthorized if expired or revoked.
    """
    if not session_id:
        return
    row = repositories.get_user_session(db, session_id)
    if row is None:
        return
    now = _utcnow()
    if row.revoked_at is not None:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "SESSION_REVOKED",
                "message": "Your session has been revoked. Start a new session to continue.",
            },
        )
    if row.expires_at < now:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "SESSION_EXPIRED",
                "message": "Your session has expired. Start a new session to continue.",
            },
        )
    repositories.touch_user_session_if_stale(db, row)


def is_ws_session_valid(db: Session, session_id: Optional[str]) -> bool:
    """Return False if `session_id` has been explicitly revoked or expired."""
    if not session_id:
        return True
    row = repositories.get_user_session(db, session_id)
    if row is None:
        return True
    now = _utcnow()
    return row.revoked_at is None and row.expires_at >= now


def enforce_owner_access(
    owner_session_id: Optional[str],
    presented_session_id: Optional[str],
    *,
    resource_label: str = "resource",
) -> None:
    """Deny with 403 if an owned resource's owner doesn't match the caller."""
    if owner_session_id is None:
        return
    if presented_session_id != owner_session_id:
        raise HTTPException(
            status_code=403,
            detail=f"Access denied: you do not have permission to access this {resource_label}.",
        )


def enforce_session_record_access(
    record_session_id: str,
    caller_session_id: str,
    *,
    resource_label: str = "agent record",
) -> None:
    """Enforce ownership of session-scoped agent execution and approval records."""
    if record_session_id != caller_session_id:
        raise HTTPException(
            status_code=403,
            detail=f"Access denied: this {resource_label} belongs to a different session.",
        )


def require_project_access(
    db: Session,
    project_id: str,
    presented_session_id: Optional[str],
) -> ProjectModel:
    validate_session_lifecycle(db, presented_session_id)
    project = repositories.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    enforce_owner_access(project.owner_session_id, presented_session_id, resource_label="project")
    return project


def require_circuit_access(
    db: Session,
    circuit_id: str,
    presented_session_id: Optional[str],
) -> CircuitModel:
    validate_session_lifecycle(db, presented_session_id)
    circuit = repositories.get_circuit(db, circuit_id)
    if circuit is None:
        raise HTTPException(status_code=404, detail=f"Circuit '{circuit_id}' not found")
    enforce_owner_access(circuit.owner_session_id, presented_session_id, resource_label="circuit")
    if circuit.project is not None:
        enforce_owner_access(
            circuit.project.owner_session_id,
            presented_session_id,
            resource_label="project",
        )
    return circuit


def require_approval_access(
    db: Session,
    approval_id: str,
    caller_session_id: str,
) -> tuple[AgentApprovalRequestModel, CircuitModel]:
    validate_session_lifecycle(db, caller_session_id)
    approval = repositories.get_agent_approval(db, approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail=f"Approval request '{approval_id}' not found")
    enforce_session_record_access(approval.session_id, caller_session_id, resource_label="approval request")
    circuit = repositories.get_circuit(db, approval.circuit_id)
    if circuit is None:
        raise HTTPException(status_code=404, detail=f"Circuit '{approval.circuit_id}' not found")
    if circuit.owner_session_id is not None and circuit.owner_session_id != caller_session_id:
        raise HTTPException(status_code=403, detail="Access denied: you do not own this circuit.")
    return approval, circuit


def require_execution_access(
    db: Session,
    execution_id: str,
    caller_session_id: str,
) -> AgentExecutionModel:
    validate_session_lifecycle(db, caller_session_id)
    execution = repositories.get_agent_execution(db, execution_id)
    if execution is None:
        raise HTTPException(status_code=404, detail=f"Agent execution '{execution_id}' not found")
    enforce_session_record_access(execution.session_id, caller_session_id, resource_label="agent execution")
    return execution


def resolve_effective_llm_for_session(
    db: Session,
    session_id: Optional[str],
    app_settings: Optional[Settings] = None,
) -> tuple[str, str]:
    """
    Resolve caller-selected (provider, model) persisted on their session,
    falling back cleanly to server defaults if absent, expired, or unconfigured.
    """
    cfg = app_settings or settings
    if session_id:
        row = repositories.get_user_session(db, session_id)
        now = _utcnow()
        if (
            row is not None
            and row.revoked_at is None
            and row.expires_at >= now
            and row.llm_provider
        ):
            provider = row.llm_provider.lower().strip()
            ollama_prod_blocked = (
                provider == "ollama"
                and cfg.is_production
                and ProviderFactory._is_localhost_url(cfg.ollama_base_url)
            )
            if (
                not ollama_prod_blocked
                and ProviderFactory.is_provider_configured(provider, cfg)
            ):
                model = (row.llm_model or "").strip() or ProviderFactory.default_model_for(provider)
                return provider, model
    return cfg.llm_provider.lower().strip(), cfg.llm_model.strip()
