"""
Circuit router — Phase 2 & Phase 5.

Adds ownership enforcement, paginated version history, semantic circuit version
comparison, non-destructive version restore, and live WebSocket sync on mutation.
All mutations flow through CircuitMutationService (single validated path).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
import structlog

_audit_log = structlog.get_logger(__name__)

from app.api.dependencies import (
    extract_presented_session_id,
    require_authenticated_user,
    require_circuit_access,
    require_project_access,
)
from app.api.ws import manager as ws_manager
from app.config import settings
from app.core.circuit.diff import compute_circuit_diff
from app.core.circuit.models import (
    Circuit,
    GateParameter,
    GateType,
    InitialState,
    ValidationResult,
)
from app.core.circuit.mutations import CircuitMutationService
from app.core.circuit.validator import CircuitValidator
from app.db import repositories as repo
from app.db.database import get_db

router = APIRouter(prefix="/circuit", tags=["circuit"])


# ── Helpers ───────────────────────────────────────────────────────────────────

def _load_circuit_or_404(circuit_id: str, db: Session, request: Request) -> Circuit:
    presented_session = extract_presented_session_id(request)
    model = repo.get_circuit(db, circuit_id)
    if model is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "CIRCUIT_NOT_FOUND", "message": "Circuit not found"},
        )
    require_circuit_access(db, circuit_id, presented_session)
    return Circuit.model_validate(model.circuit_json)


def _version_check(circuit: Circuit, circuit_version: Optional[int]) -> None:
    """Raise 409 if the client's version is stale."""
    if circuit_version is not None and circuit.version != circuit_version:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "VERSION_CONFLICT",
                "message": (
                    f"Circuit version mismatch: client has version {circuit_version}, "
                    f"server has version {circuit.version}."
                ),
                "server_version": circuit.version,
            },
        )


def _on_circuit_mutated(db: Session, updated: Circuit) -> None:
    """Invalidate stale approvals and broadcast live circuit updates over WebSocket."""
    stale = repo.invalidate_stale_pending_approvals(db, updated.circuit_id, updated.version)
    for app_row in stale:
        evt = repo.append_agent_activity_event(
            db,
            execution_id=app_row.execution_id,
            circuit_id=updated.circuit_id,
            session_id=app_row.session_id,
            event_type="approval_invalidated",
            title="Stale Approval Invalidated",
            status="invalidated",
            description=(
                f"Approval {app_row.approval_id[:8]} invalidated after circuit moved "
                f"from v{app_row.base_version} to v{updated.version}."
            ),
            operation_id=app_row.approval_id,
            circuit_version=updated.version,
        )
        ws_manager.emit_from_thread(
            updated.circuit_id,
            {
                "type": "approval_resolved",
                "circuit_id": updated.circuit_id,
                "approval_id": app_row.approval_id,
                "status": "invalidated",
                "decision_reason": app_row.decision_reason,
            },
        )
        ws_manager.emit_from_thread(
            updated.circuit_id,
            {
                "type": "agent_activity",
                "circuit_id": updated.circuit_id,
                "event": {
                    "event_id": evt.event_id,
                    "execution_id": evt.execution_id,
                    "event_type": evt.event_type,
                    "title": evt.title,
                    "status": evt.status,
                    "description": evt.description,
                    "circuit_version": evt.circuit_version,
                    "operation_id": evt.operation_id,
                    "created_at": evt.created_at.isoformat(),
                },
            },
        )

    ws_manager.emit_from_thread(
        updated.circuit_id,
        {
            "type": "circuit_updated",
            "circuit_id": updated.circuit_id,
            "version": updated.version,
            "circuit": updated.model_dump(mode="json"),
        },
    )
    _audit_log.info(
        "circuit.mutated",
        circuit_id=updated.circuit_id,
        circuit_version=updated.version,
        num_qubits=updated.num_qubits,
        num_gates=len(updated.gates),
        invalidated_approvals=len(stale),
    )


# ── Request/Response schemas ──────────────────────────────────────────────────

class CreateCircuitRequest(BaseModel):
    name: str
    num_qubits: int = 1
    project_id: Optional[str] = None


class HistoryEntry(BaseModel):
    mutation_id: str
    from_version: int
    to_version: int
    action: str
    actor: str
    summary: Optional[str]
    created_at: datetime


class VersionHistoryItem(HistoryEntry):
    diff_summary: Optional[str] = None
    added_gates_count: int = 0
    removed_gates_count: int = 0
    modified_gates_count: int = 0


class PaginatedVersionsResponse(BaseModel):
    circuit_id: str
    current_version: int
    total: int
    limit: int
    offset: int
    available_versions: list[int]
    items: list[VersionHistoryItem]


class RenameCircuitRequest(BaseModel):
    name: str
    circuit_version: Optional[int] = None


class AddGateRequest(BaseModel):
    gate_type: GateType
    target_qubit_id: str
    step: int
    control_qubit_id: Optional[str] = None
    parameters: Optional[GateParameter] = None
    circuit_version: Optional[int] = None


class ReplaceGateRequest(BaseModel):
    new_gate_type: GateType
    circuit_version: Optional[int] = None


class UpdateGateParamsRequest(BaseModel):
    parameters: GateParameter
    circuit_version: Optional[int] = None


class MoveGateRequest(BaseModel):
    new_step: int
    new_target_qubit_id: str
    circuit_version: Optional[int] = None


class AddQubitRequest(BaseModel):
    label: Optional[str] = None
    initial_state: InitialState = InitialState.ZERO
    circuit_version: Optional[int] = None


class RenameQubitRequest(BaseModel):
    label: str
    circuit_version: Optional[int] = None


# ── Endpoints — circuit lifecycle ─────────────────────────────────────────────

@router.post("", response_model=Circuit, status_code=201)
def create_circuit(
    body: CreateCircuitRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Create a new empty circuit."""
    if body.num_qubits < 1 or body.num_qubits > settings.max_circuit_qubits:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "QUBIT_LIMIT_EXCEEDED",
                "message": f"num_qubits must be between 1 and {settings.max_circuit_qubits}.",
            },
        )
    session_id, user = require_authenticated_user(db, extract_presented_session_id(request))
    project_id = body.project_id
    if not project_id:
        projects = repo.list_projects(db, owner_user_id=user.user_id)
        default = next((p for p in projects if p.name == "Default"), None)
        if default is None:
            default = repo.create_project(
                db,
                "Default",
                owner_session_id=session_id,
                owner_user_id=user.user_id,
            )
        project_id = default.project_id
    else:
        require_project_access(db, project_id, session_id)

    circuit = Circuit.empty(project_id=project_id, name=body.name, num_qubits=body.num_qubits)
    circuit_model = repo.create_circuit(
        db=db,
        project_id=project_id,
        name=circuit.name,
        circuit_json=circuit.model_dump(mode="json"),
        owner_session_id=session_id,
        owner_user_id=user.user_id,
    )
    circuit.circuit_id = circuit_model.circuit_id
    repo.update_circuit(db, circuit_model.circuit_id, circuit.model_dump(mode="json"), 1)
    return circuit


@router.get("/{circuit_id}", response_model=Circuit)
def get_circuit(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Retrieve a circuit by ID."""
    return _load_circuit_or_404(circuit_id, db, request)


@router.patch("/{circuit_id}", response_model=Circuit)
def rename_circuit(
    circuit_id: str,
    body: RenameCircuitRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Rename a circuit."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    _version_check(circuit, body.circuit_version)
    svc = CircuitMutationService(db)
    updated, _ = svc.rename_circuit(circuit, body.name)
    _on_circuit_mutated(db, updated)
    return updated


@router.delete("/{circuit_id}")
def delete_circuit(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete a circuit inside a project along with its simulations, history, and AI chat."""
    _ = _load_circuit_or_404(circuit_id, db, request)
    ok = repo.delete_circuit(db, circuit_id)
    if not ok:
        raise HTTPException(
            status_code=404,
            detail={"error": "CIRCUIT_NOT_FOUND", "message": "Circuit not found"},
        )
    return {"deleted": True, "circuit_id": circuit_id}


@router.delete("/{circuit_id}/history")
def clear_circuit_history_entries(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete all version mutation history entries recorded for a circuit."""
    _ = _load_circuit_or_404(circuit_id, db, request)
    deleted_count = repo.clear_circuit_history(db, circuit_id)
    return {"deleted": True, "circuit_id": circuit_id, "deleted_count": deleted_count}


@router.delete("/{circuit_id}/history/{mutation_id}")
def delete_circuit_history_entry(
    circuit_id: str,
    mutation_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete a specific version mutation history entry for a circuit."""
    _ = _load_circuit_or_404(circuit_id, db, request)
    deleted = repo.delete_circuit_history_entry(db, circuit_id, mutation_id)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail={"error": "HISTORY_ENTRY_NOT_FOUND", "message": "History entry not found."},
        )
    return {"deleted": True, "circuit_id": circuit_id, "mutation_id": mutation_id}


@router.get("/{circuit_id}/history", response_model=List[HistoryEntry])
def get_history(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> List[HistoryEntry]:
    """Return the flat mutation history list (backwards-compatible Phase 2 contract)."""
    _ = _load_circuit_or_404(circuit_id, db, request)
    records = repo.get_circuit_history(db, circuit_id)
    return [
        HistoryEntry(
            mutation_id=r.mutation_id,
            from_version=r.from_version,
            to_version=r.to_version,
            action=r.action,
            actor=r.actor,
            summary=r.summary,
            created_at=r.created_at,
        )
        for r in records
    ]


@router.get("/{circuit_id}/versions", response_model=PaginatedVersionsResponse)
def list_versions(
    circuit_id: str,
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedVersionsResponse:
    """Paginated version history with per-mutation semantic diff summaries."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    records, total = repo.get_circuit_history_paginated(
        db, circuit_id, limit=limit, offset=offset
    )
    all_records = repo.get_circuit_history(db, circuit_id)
    versions_set = {1, circuit.version}
    for r in all_records:
        versions_set.add(r.from_version)
        versions_set.add(r.to_version)

    items: list[VersionHistoryItem] = []
    for r in records:
        diff = compute_circuit_diff(r.before_json, r.after_json)
        stats = diff.get("stats", {})
        items.append(
            VersionHistoryItem(
                mutation_id=r.mutation_id,
                from_version=r.from_version,
                to_version=r.to_version,
                action=r.action,
                actor=r.actor,
                summary=r.summary,
                created_at=r.created_at,
                diff_summary=diff.get("summary"),
                added_gates_count=int(stats.get("added_count", 0)),
                removed_gates_count=int(stats.get("removed_count", 0)),
                modified_gates_count=int(stats.get("modified_count", 0)),
            )
        )

    return PaginatedVersionsResponse(
        circuit_id=circuit_id,
        current_version=circuit.version,
        total=total,
        limit=limit,
        offset=offset,
        available_versions=sorted(versions_set),
        items=items,
    )


@router.get("/{circuit_id}/compare")
def compare_versions(
    circuit_id: str,
    request: Request,
    from_version: int = Query(ge=1),
    to_version: int = Query(ge=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Compute semantic structural diff between two historical/current versions."""
    _ = _load_circuit_or_404(circuit_id, db, request)
    before_snap = repo.get_circuit_snapshot_by_version(db, circuit_id, from_version)
    after_snap = repo.get_circuit_snapshot_by_version(db, circuit_id, to_version)
    if before_snap is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "VERSION_NOT_FOUND", "message": f"Version v{from_version} not found."},
        )
    if after_snap is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "VERSION_NOT_FOUND", "message": f"Version v{to_version} not found."},
        )
    diff = compute_circuit_diff(before_snap, after_snap)
    diff["circuit_id"] = circuit_id
    return diff


@router.post("/{circuit_id}/restore/{target_version}", response_model=Circuit)
def restore_version(
    circuit_id: str,
    target_version: int,
    request: Request,
    circuit_version: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> Circuit:
    """
    Restore an earlier circuit version by creating a new head version (`current + 1`),
    keeping the entire mutation history immutable and auditable.
    """
    current = _load_circuit_or_404(circuit_id, db, request)
    _version_check(current, circuit_version)
    svc = CircuitMutationService(db)
    restored, err = svc.restore_version(circuit_id, target_version, actor="user")
    if restored is None:
        status = 409 if current.version == target_version else 404
        raise HTTPException(
            status_code=status,
            detail={"error": "RESTORE_FAILED", "message": err or "Could not restore version."},
        )
    _on_circuit_mutated(db, restored)
    return restored


# ── Gate endpoints ─────────────────────────────────────────────────────────────

@router.post("/{circuit_id}/gates", response_model=Circuit, status_code=201)
def add_gate(
    circuit_id: str,
    body: AddGateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Add a gate to the circuit."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    _version_check(circuit, body.circuit_version)
    if len(circuit.gates) >= settings.max_circuit_gates:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "GATE_LIMIT_EXCEEDED",
                "message": f"Circuit has reached the configured maximum of {settings.max_circuit_gates} gates.",
            },
        )
    svc = CircuitMutationService(db)
    updated, validation = svc.add_gate(
        circuit,
        gate_type=body.gate_type,
        target_qubit_id=body.target_qubit_id,
        step=body.step,
        control_qubit_id=body.control_qubit_id,
        parameters=body.parameters,
    )
    if not validation.is_valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "VALIDATION_FAILED",
                "message": "Gate could not be added due to validation errors.",
                "validation": validation.model_dump(),
            },
        )
    _on_circuit_mutated(db, updated)
    return updated


@router.delete("/{circuit_id}/gates/{gate_id}", response_model=Circuit)
def remove_gate(
    circuit_id: str,
    gate_id: str,
    request: Request,
    circuit_version: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> Circuit:
    """Remove a gate by ID."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    _version_check(circuit, circuit_version)
    svc = CircuitMutationService(db)
    updated, validation = svc.remove_gate(circuit, gate_id)
    if not validation.is_valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "VALIDATION_FAILED",
                "message": "Gate could not be removed.",
                "validation": validation.model_dump(),
            },
        )
    _on_circuit_mutated(db, updated)
    return updated


@router.put("/{circuit_id}/gates/{gate_id}", response_model=Circuit)
def replace_gate(
    circuit_id: str,
    gate_id: str,
    body: ReplaceGateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Replace a gate's type."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    _version_check(circuit, body.circuit_version)
    svc = CircuitMutationService(db)
    updated, validation = svc.replace_gate(circuit, gate_id, body.new_gate_type)
    if not validation.is_valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "VALIDATION_FAILED",
                "message": "Gate could not be replaced.",
                "validation": validation.model_dump(),
            },
        )
    _on_circuit_mutated(db, updated)
    return updated


@router.patch("/{circuit_id}/gates/{gate_id}/params", response_model=Circuit)
def update_gate_params(
    circuit_id: str,
    gate_id: str,
    body: UpdateGateParamsRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Update rotation parameters for a gate."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    _version_check(circuit, body.circuit_version)
    svc = CircuitMutationService(db)
    updated, validation = svc.update_gate_parameters(circuit, gate_id, body.parameters)
    if not validation.is_valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "VALIDATION_FAILED",
                "message": "Gate parameters could not be updated.",
                "validation": validation.model_dump(),
            },
        )
    _on_circuit_mutated(db, updated)
    return updated


@router.patch("/{circuit_id}/gates/{gate_id}/position", response_model=Circuit)
def move_gate(
    circuit_id: str,
    gate_id: str,
    body: MoveGateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Move a gate to a new column and qubit."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    _version_check(circuit, body.circuit_version)
    svc = CircuitMutationService(db)
    updated, validation = svc.move_gate(
        circuit, gate_id, body.new_step, body.new_target_qubit_id
    )
    if not validation.is_valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "VALIDATION_FAILED",
                "message": "Gate could not be moved.",
                "validation": validation.model_dump(),
            },
        )
    _on_circuit_mutated(db, updated)
    return updated


# ── Qubit endpoints ────────────────────────────────────────────────────────────

@router.post("/{circuit_id}/qubits", response_model=Circuit, status_code=201)
def add_qubit(
    circuit_id: str,
    body: AddQubitRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Add a qubit to the circuit."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    _version_check(circuit, body.circuit_version)
    if circuit.num_qubits >= settings.max_circuit_qubits:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "QUBIT_LIMIT_EXCEEDED",
                "message": f"Circuit has reached the configured maximum of {settings.max_circuit_qubits} qubits.",
            },
        )
    svc = CircuitMutationService(db)
    updated, _ = svc.add_qubit(circuit, label=body.label, initial_state=body.initial_state)
    _on_circuit_mutated(db, updated)
    return updated


@router.delete("/{circuit_id}/qubits/{qubit_id}", response_model=Circuit)
def remove_qubit(
    circuit_id: str,
    qubit_id: str,
    request: Request,
    circuit_version: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> Circuit:
    """Remove a qubit. Fails if any gates reference it."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    _version_check(circuit, circuit_version)
    svc = CircuitMutationService(db)
    updated, validation = svc.remove_qubit(circuit, qubit_id)
    if not validation.is_valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "VALIDATION_FAILED",
                "message": "Qubit could not be removed.",
                "validation": validation.model_dump(),
            },
        )
    _on_circuit_mutated(db, updated)
    return updated


# ── Undo / Redo ────────────────────────────────────────────────────────────────

@router.post("/{circuit_id}/undo", response_model=Circuit)
def undo(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Circuit:
    """Revert the circuit to its state before the last mutation."""
    _ = _load_circuit_or_404(circuit_id, db, request)
    svc = CircuitMutationService(db)
    reverted = svc.undo(circuit_id)
    if reverted is None:
        raise HTTPException(
            status_code=422,
            detail={"error": "NOTHING_TO_UNDO", "message": "No previous state to undo to."},
        )
    _on_circuit_mutated(db, reverted)
    return reverted


# ── Validation ─────────────────────────────────────────────────────────────────

@router.post("/{circuit_id}/validate", response_model=ValidationResult)
def validate_circuit(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> ValidationResult:
    """Run full structural validation on the circuit and return all issues."""
    circuit = _load_circuit_or_404(circuit_id, db, request)
    validator = CircuitValidator()
    return validator.validate(circuit)
