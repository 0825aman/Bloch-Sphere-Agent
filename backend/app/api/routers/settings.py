"""
Settings & Session Lifecycle REST router — Phase 4, 5 & 6.

Exposes strictly non-secret application settings, LLM connectivity check,
and stateful session issuance / revocation backed by `user_sessions`.
API keys are NEVER returned or accepted from the frontend.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import (
    SESSION_COOKIE_NAME,
    extract_presented_session_id,
    generate_session_id,
)
from app.config import settings
from app.core.agent.providers import ProviderFactory
from app.db import repositories as repo
from app.db.database import get_db

router = APIRouter(prefix="/settings", tags=["settings"])


class PublicSettingsResponse(BaseModel):
    llm_provider: str
    llm_model: str
    agent_enabled: bool
    auto_simulate_threshold: int
    simulation_debounce_ms: int
    configured_providers: list[str]
    max_requests_per_user_per_hour: int
    max_requests_per_day_global: int
    max_circuit_qubits: int
    max_simulation_shots: int
    max_simulation_memory_mb: float


class LLMHealthCheckResponse(BaseModel):
    provider: str
    reachable: bool
    model: str
    latency_ms: int
    message: str


class SimulationSettingsUpdate(BaseModel):
    auto_simulate_threshold: int = Field(ge=1, le=20)


class SessionInfoResponse(BaseModel):
    session_id: str
    authenticated: bool = True
    expires_at: Optional[datetime] = None


class SessionRevokeResponse(BaseModel):
    revoked: bool
    session_id: Optional[str] = None


@router.post("/session", response_model=SessionInfoResponse)
@router.get("/session", response_model=SessionInfoResponse)
def ensure_session_cookie(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> SessionInfoResponse:
    """
    Issue or renew a server-tracked HttpOnly session cookie with configured TTL.
    If the presented session has been revoked or expired, mints a fresh session.
    """
    existing = extract_presented_session_id(request)
    session_id = existing or generate_session_id()

    if existing:
        existing_row = repo.get_user_session(db, existing)
        if existing_row is not None and existing_row.revoked_at is not None:
            session_id = generate_session_id()

    sess_row = repo.create_or_touch_user_session(
        db,
        session_id,
        ttl_hours=settings.session_ttl_hours,
        user_agent=request.headers.get("user-agent"),
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return SessionInfoResponse(
        session_id=session_id,
        authenticated=True,
        expires_at=sess_row.expires_at,
    )


@router.post("/session/revoke", response_model=SessionRevokeResponse)
def revoke_current_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> SessionRevokeResponse:
    """Revoke the caller's session server-side and clear the session cookie."""
    presented = extract_presented_session_id(request)
    if presented:
        repo.revoke_user_session(db, presented)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return SessionRevokeResponse(revoked=bool(presented), session_id=presented)


@router.get("", response_model=PublicSettingsResponse)
def get_public_settings() -> PublicSettingsResponse:
    """Return non-sensitive application, limit, and LLM provider settings."""
    return PublicSettingsResponse(
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        agent_enabled=settings.agent_enabled,
        auto_simulate_threshold=settings.auto_simulate_threshold,
        simulation_debounce_ms=settings.simulation_debounce_ms,
        configured_providers=ProviderFactory.configured_providers(settings),
        max_requests_per_user_per_hour=settings.agent_max_requests_per_user_per_hour,
        max_requests_per_day_global=settings.agent_max_requests_per_day_global,
        max_circuit_qubits=settings.max_circuit_qubits,
        max_simulation_shots=settings.max_simulation_shots,
        max_simulation_memory_mb=settings.max_simulation_memory_mb,
    )


@router.post("/llm/check", response_model=LLMHealthCheckResponse)
def check_llm_connectivity() -> LLMHealthCheckResponse:
    """Test connectivity to the currently configured backend LLM provider."""
    result = ProviderFactory.check_connectivity(app_settings=settings)
    return LLMHealthCheckResponse(**result)


@router.put("/simulation", response_model=PublicSettingsResponse)
def update_simulation_settings(body: SimulationSettingsUpdate) -> PublicSettingsResponse:
    """Update auto-simulation qubit threshold clamped to configured hardware limit."""
    settings.auto_simulate_threshold = min(body.auto_simulate_threshold, settings.max_circuit_qubits)
    return get_public_settings()
