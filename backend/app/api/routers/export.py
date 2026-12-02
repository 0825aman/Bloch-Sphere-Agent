"""
Export & Sharing REST router — Phase 5.

Provides verified exports for:
  - Circuit artifacts (OpenQASM 2.0, OpenQASM 3.0, Canonical JSON)
  - Authoritative simulation & measurement data (JSON, CSV)
  - Structured Circuit Execution Reports (Markdown + ASCII diagram, JSON)
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session
import structlog

_export_log = structlog.get_logger(__name__)

from app.api.dependencies import extract_presented_session_id, require_circuit_access, resolve_session_id
from app.core.circuit.exporter import (
    export_circuit_payload,
    export_execution_report,
    export_simulation_payload,
)
from app.core.circuit.models import Circuit
from app.core.circuit.validator import CircuitValidator
from app.db import repositories as repo
from app.db.database import get_db

router = APIRouter(prefix="/export", tags=["export"])


def _load_authorized_circuit(circuit_id: str, request: Request, db: Session) -> Circuit:
    presented = extract_presented_session_id(request)
    model = require_circuit_access(db, circuit_id, presented)
    return Circuit.model_validate(model.circuit_json)


@router.get("/{circuit_id}/circuit")
def export_circuit(
    circuit_id: str,
    request: Request,
    format: str = Query(default="openqasm2", pattern="^(openqasm2|qasm2|openqasm3|qasm3|json)$"),
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    circuit = _load_authorized_circuit(circuit_id, request, db)
    validation = CircuitValidator().validate(circuit)
    try:
        exported = export_circuit_payload(circuit, format, validation=validation)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={"error": "EXPORT_VALIDATION_FAILED", "message": str(exc)},
        ) from exc

    _export_log.info(
        "export.generated",
        artifact="circuit",
        format=format,
        circuit_id=circuit_id,
        circuit_version=circuit.version,
    )

    if download:
        return Response(
            content=exported["content"],
            media_type=exported["media_type"],
            headers={
                "Content-Disposition": f'attachment; filename="{exported["filename"]}"'
            },
        )
    return exported


@router.get("/{circuit_id}/simulation")
def export_simulation(
    circuit_id: str,
    request: Request,
    format: str = Query(default="json", pattern="^(json|csv)$"),
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    circuit = _load_authorized_circuit(circuit_id, request, db)
    latest_sim = repo.get_latest_simulation(db, circuit_id)
    latest_meas = repo.get_latest_execution_run_by_type(db, circuit_id, "measurement")

    sim_dict = latest_sim.result_json if latest_sim is not None else None
    meas_dict = latest_meas.result_json if latest_meas is not None else None
    is_stale = (
        latest_sim is not None and latest_sim.circuit_version != circuit.version
    ) or (
        latest_meas is not None and latest_meas.circuit_version != circuit.version
    )

    try:
        exported = export_simulation_payload(
            circuit,
            format,
            sim_result=sim_dict,
            measurement_result=meas_dict,
            is_stale=is_stale,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail={"error": "NO_SIMULATION_RESULTS", "message": str(exc)},
        ) from exc

    if download:
        return Response(
            content=exported["content"],
            media_type=exported["media_type"],
            headers={
                "Content-Disposition": f'attachment; filename="{exported["filename"]}"'
            },
        )
    return exported


@router.get("/{circuit_id}/report")
def export_report(
    circuit_id: str,
    request: Request,
    format: str = Query(default="markdown", pattern="^(markdown|md|json)$"),
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    circuit = _load_authorized_circuit(circuit_id, request, db)
    validation = CircuitValidator().validate(circuit)

    latest_sim = repo.get_latest_simulation(db, circuit_id)
    latest_meas = repo.get_latest_execution_run_by_type(db, circuit_id, "measurement")
    sim_dict = latest_sim.result_json if latest_sim is not None else None
    meas_dict = latest_meas.result_json if latest_meas is not None else None
    is_stale = (
        latest_sim is not None and latest_sim.circuit_version != circuit.version
    )

    history_rows = repo.get_circuit_history(db, circuit_id)
    history_entries = [
        {
            "from_version": r.from_version,
            "to_version": r.to_version,
            "actor": r.actor,
            "action": r.action,
            "summary": r.summary,
            "created_at": r.created_at.isoformat(),
        }
        for r in history_rows[:20]
    ]

    session_id = resolve_session_id(request)
    exec_rows, _ = repo.list_agent_executions(db, circuit_id, session_id=session_id, limit=10)
    exec_entries = [
        {
            "execution_id": ex.execution_id,
            "status": ex.status,
            "user_message": ex.user_message,
            "circuit_version_start": ex.circuit_version_start,
            "circuit_version_end": ex.circuit_version_end,
            "created_at": ex.created_at.isoformat(),
        }
        for ex in exec_rows
    ]

    exported = export_execution_report(
        circuit,
        format,
        validation=validation,
        sim_result=sim_dict,
        measurement_result=meas_dict,
        history_entries=history_entries,
        agent_executions=exec_entries,
        is_stale=is_stale,
    )

    if download:
        return Response(
            content=exported["content"],
            media_type=exported["media_type"],
            headers={
                "Content-Disposition": f'attachment; filename="{exported["filename"]}"'
            },
        )
    return exported
