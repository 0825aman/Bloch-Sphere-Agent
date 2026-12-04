"""
Simulation router — Phase 3 & Phase 5.

Endpoints:
  POST /simulation/single-qubit          (Phase 1 — unchanged)
  POST /simulation/run                   Run full statevector simulation (+ WS events)
  GET  /simulation/{circuit_id}/latest   Get latest full simulation result (with true is_stale)
  GET  /simulation/{circuit_id}/evidence Combined evidence bundle (statevector + measurement + provenance)
  GET  /simulation/{circuit_id}/status   Get latest execution run status
  POST /simulation/steps                 Run step-by-step simulation (+ WS events)
  GET  /simulation/steps/{run_id}        Get all step results for a run
  GET  /simulation/steps/{run_id}/{step} Get a single step result
  POST /simulation/measure               Sampled measurement run (persisted + WS event)
  GET  /simulation/run/{run_id}          Get a specific run record
  WS   /simulation/ws/{circuit_id}       Real-time simulation, mutation & agent activity events
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sqlalchemy.orm import Session
import structlog

_sim_log = structlog.get_logger(__name__)

from app.api.dependencies import (
    extract_presented_session_id,
    extract_ws_session_id,
    is_ws_circuit_authorized,
    require_authenticated_user,
    require_circuit_access,
)
from app.api.ws import manager as ws_manager
from app.core.circuit.models import Circuit
from app.core.simulation.engine import (
    measure_circuit,
    simulate_circuit,
    simulate_circuit_steps,
    simulate_single_qubit,
)
from app.core.simulation.limits import SimulationResourceError
from app.core.simulation.results import (
    MeasurementResult,
    MultiQubitSimRequest,
    MultiQubitSimResponse,
    SimulationResult,
    SingleQubitSimRequest,
    SingleQubitSimResponse,
)
from app.db import repositories as repo
from app.db.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/simulation", tags=["simulation"])


# ── Phase 1 endpoint (unchanged) ─────────────────────────────────────────────

@router.post("/single-qubit", response_model=SingleQubitSimResponse)
def simulate_single_qubit_endpoint(
    body: SingleQubitSimRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> SingleQubitSimResponse:
    """Apply a single quantum gate to a qubit and return the resulting Bloch state."""
    require_authenticated_user(db, extract_presented_session_id(request))
    try:
        return simulate_single_qubit(body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"error": "INVALID_GATE", "message": str(exc)}) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail={"error": "SIMULATION_ERROR", "message": str(exc)}) from exc


# ── Helpers ───────────────────────────────────────────────────────────────────

def _authorized_circuit(circuit_id: str, request: Request, db: Session):
    presented = extract_presented_session_id(request)
    model = repo.get_circuit(db, circuit_id)
    if model is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "CIRCUIT_NOT_FOUND", "message": f"Circuit {circuit_id} not found"},
        )
    return require_circuit_access(db, circuit_id, presented)


# ── Phase 3 & 5 endpoints ─────────────────────────────────────────────────────

class MeasureRequest(BaseModel):
    circuit_id: str
    circuit_version: int | None = None
    shots: int = 1024


class RunStatusResponse(BaseModel):
    run_id: str
    circuit_id: str
    circuit_version: int
    run_type: str = "statevector"
    status: str
    num_steps: int | None
    started_at: str
    completed_at: str | None


class SimulationEvidenceResponse(BaseModel):
    circuit_id: str
    circuit_version: int
    has_statevector: bool
    has_measurement: bool
    is_statevector_stale: bool
    is_measurement_stale: bool
    statevector_result: Optional[SimulationResult] = None
    measurement_result: Optional[MeasurementResult] = None
    provenance_summary: dict[str, str]
    latest_run: Optional[RunStatusResponse] = None


@router.post("/run", response_model=MultiQubitSimResponse)
def run_simulation(
    body: MultiQubitSimRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MultiQubitSimResponse:
    """Run an authoritative full statevector simulation and broadcast live WS events."""
    circuit_model = _authorized_circuit(body.circuit_id, request, db)

    if body.circuit_version is not None and circuit_model.version != body.circuit_version:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "VERSION_CONFLICT",
                "message": f"Circuit version mismatch: expected {body.circuit_version}, got {circuit_model.version}",
                "current_version": circuit_model.version,
            },
        )

    run = repo.create_execution_run(
        db,
        circuit_model.circuit_id,
        circuit_model.version,
        run_type="statevector",
    )
    ws_manager.emit_from_thread(
        circuit_model.circuit_id,
        {
            "type": "simulation_started",
            "circuit_id": circuit_model.circuit_id,
            "run_id": run.run_id,
            "circuit_version": circuit_model.version,
        },
    )

    try:
        circuit = Circuit(**circuit_model.circuit_json)
        sim_result = simulate_circuit(circuit)
    except SimulationResourceError as exc:
        repo.update_execution_run(db, run.run_id, status="failed")
        ws_manager.emit_from_thread(
            circuit_model.circuit_id,
            {
                "type": "simulation_failed",
                "circuit_id": circuit_model.circuit_id,
                "run_id": run.run_id,
                "error": exc.message,
            },
        )
        raise HTTPException(
            status_code=exc.http_status,
            detail={"error": exc.code, "message": exc.message},
        ) from exc
    except Exception as exc:
        repo.update_execution_run(db, run.run_id, status="failed")
        ws_manager.emit_from_thread(
            circuit_model.circuit_id,
            {
                "type": "simulation_failed",
                "circuit_id": circuit_model.circuit_id,
                "run_id": run.run_id,
                "error": str(exc),
            },
        )
        logger.error("Simulation failed for circuit %s: %s", body.circuit_id, exc)
        raise HTTPException(
            status_code=500,
            detail={"error": "SIMULATION_FAILED", "message": str(exc)},
        ) from exc

    result_record = repo.save_simulation_result(
        db,
        circuit_id=circuit_model.circuit_id,
        circuit_version=circuit_model.version,
        result_json=sim_result.model_dump(mode="json"),
    )
    repo.update_execution_run(db, run.run_id, status="completed", num_steps=1)

    ws_manager.emit_from_thread(
        circuit_model.circuit_id,
        {
            "type": "simulation_completed",
            "circuit_id": circuit_model.circuit_id,
            "run_id": run.run_id,
            "payload": sim_result.model_dump(mode="json"),
        },
    )
    _sim_log.info(
        "simulation.completed",
        circuit_id=circuit_model.circuit_id,
        circuit_version=circuit_model.version,
        run_id=run.run_id,
        execution_time_ms=sim_result.execution_time_ms,
        is_entangled=sim_result.entanglement_info.is_entangled,
    )

    return MultiQubitSimResponse(
        run_id=run.run_id,
        simulation_id=result_record.simulation_id,
        circuit_id=circuit_model.circuit_id,
        circuit_version=circuit_model.version,
        result=sim_result,
    )


@router.get("/{circuit_id}/latest", response_model=SimulationResult)
def get_latest_simulation(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> SimulationResult:
    """Return the most recent full-circuit simulation result with accurate staleness."""
    circuit_model = _authorized_circuit(circuit_id, request, db)

    result_record = repo.get_latest_simulation(db, circuit_id)
    if result_record is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "NO_SIMULATION", "message": "No simulation results found for this circuit"},
        )

    sim = SimulationResult(**result_record.result_json)
    sim.is_stale = result_record.circuit_version != circuit_model.version
    return sim


@router.get("/{circuit_id}/evidence", response_model=SimulationEvidenceResponse)
def get_simulation_evidence(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> SimulationEvidenceResponse:
    """Return combined authoritative simulation, density matrix, measurement, and provenance bundle."""
    circuit_model = _authorized_circuit(circuit_id, request, db)

    latest_sim_row = repo.get_latest_simulation(db, circuit_id)
    latest_meas_run = repo.get_latest_execution_run_by_type(db, circuit_id, "measurement")
    latest_run = repo.get_latest_execution_run(db, circuit_id)

    sv_res: Optional[SimulationResult] = None
    is_sv_stale = False
    if latest_sim_row is not None:
        sv_res = SimulationResult(**latest_sim_row.result_json)
        is_sv_stale = latest_sim_row.circuit_version != circuit_model.version
        sv_res.is_stale = is_sv_stale

    meas_res: Optional[MeasurementResult] = None
    is_meas_stale = False
    if latest_meas_run is not None and latest_meas_run.result_json:
        meas_res = MeasurementResult(**latest_meas_run.result_json)
        is_meas_stale = latest_meas_run.circuit_version != circuit_model.version

    density_note = (
        "exact_density_matrix"
        if (sv_res is not None and sv_res.density_matrix is not None)
        else "omitted_above_3_qubits"
    )

    return SimulationEvidenceResponse(
        circuit_id=circuit_id,
        circuit_version=circuit_model.version,
        has_statevector=sv_res is not None,
        has_measurement=meas_res is not None,
        is_statevector_stale=is_sv_stale,
        is_measurement_stale=is_meas_stale,
        statevector_result=sv_res,
        measurement_result=meas_res,
        provenance_summary={
            "statevector": "exact_statevector",
            "per_qubit_reduced": "derived_reduced_state",
            "density_matrix": density_note,
            "measurement": "sampled_measurement",
        },
        latest_run=(
            RunStatusResponse(
                run_id=latest_run.run_id,
                circuit_id=latest_run.circuit_id,
                circuit_version=latest_run.circuit_version,
                run_type=getattr(latest_run, "run_type", "statevector") or "statevector",
                status=latest_run.status,
                num_steps=latest_run.num_steps,
                started_at=latest_run.started_at.isoformat(),
                completed_at=latest_run.completed_at.isoformat() if latest_run.completed_at else None,
            )
            if latest_run is not None
            else None
        ),
    )


@router.get("/{circuit_id}/status", response_model=RunStatusResponse)
def get_simulation_status(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> RunStatusResponse:
    """Return the status of the most recent execution run for the given circuit."""
    _ = _authorized_circuit(circuit_id, request, db)

    run = repo.get_latest_execution_run(db, circuit_id)
    if run is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "NO_RUN", "message": "No execution runs found for this circuit"},
        )

    return RunStatusResponse(
        run_id=run.run_id,
        circuit_id=run.circuit_id,
        circuit_version=run.circuit_version,
        run_type=getattr(run, "run_type", "statevector") or "statevector",
        status=run.status,
        num_steps=run.num_steps,
        started_at=run.started_at.isoformat(),
        completed_at=run.completed_at.isoformat() if run.completed_at else None,
    )


@router.get("/{circuit_id}/runs", response_model=list[RunStatusResponse])
def list_simulation_runs(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> list[RunStatusResponse]:
    """List persisted execution runs for a circuit inside the active project."""
    _ = _authorized_circuit(circuit_id, request, db)
    runs = repo.list_execution_runs(db, circuit_id)
    return [
        RunStatusResponse(
            run_id=run.run_id,
            circuit_id=run.circuit_id,
            circuit_version=run.circuit_version,
            run_type=getattr(run, "run_type", "statevector") or "statevector",
            status=run.status,
            num_steps=run.num_steps,
            started_at=run.started_at.isoformat(),
            completed_at=run.completed_at.isoformat() if run.completed_at else None,
        )
        for run in runs
    ]


@router.delete("/run/{run_id}")
def delete_simulation_run(
    run_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete a single persisted simulation execution run and its step snapshots."""
    run = repo.get_execution_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail={"error": "RUN_NOT_FOUND", "message": f"Run {run_id} not found"})
    require_circuit_access(db, run.circuit_id, extract_presented_session_id(request))
    ok = repo.delete_execution_run(db, run.circuit_id, run_id)
    if not ok:
        raise HTTPException(status_code=404, detail={"error": "RUN_NOT_FOUND", "message": f"Run {run_id} not found"})
    return {"deleted": True, "run_id": run_id, "circuit_id": run.circuit_id}


@router.delete("/{circuit_id}")
def delete_circuit_simulation_data(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete all persisted simulation results and execution runs for a circuit inside a project."""
    _ = _authorized_circuit(circuit_id, request, db)
    counts = repo.delete_simulation_data_for_circuit(db, circuit_id)
    return {"deleted": True, "circuit_id": circuit_id, **counts}


@router.get("/run/{run_id}", response_model=RunStatusResponse)
def get_run_by_id(
    run_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> RunStatusResponse:
    """Return a specific execution run record by run_id."""
    run = repo.get_execution_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail={"error": "RUN_NOT_FOUND", "message": f"Run {run_id} not found"})
    require_circuit_access(db, run.circuit_id, extract_presented_session_id(request))

    return RunStatusResponse(
        run_id=run.run_id,
        circuit_id=run.circuit_id,
        circuit_version=run.circuit_version,
        run_type=getattr(run, "run_type", "statevector") or "statevector",
        status=run.status,
        num_steps=run.num_steps,
        started_at=run.started_at.isoformat(),
        completed_at=run.completed_at.isoformat() if run.completed_at else None,
    )


@router.get("/{circuit_id}/runs", response_model=list[RunStatusResponse])
def list_simulation_runs(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> list[RunStatusResponse]:
    """List persisted execution runs for a circuit inside the active project."""
    _ = _authorized_circuit(circuit_id, request, db)
    runs = repo.list_execution_runs(db, circuit_id)
    return [
        RunStatusResponse(
            run_id=run.run_id,
            circuit_id=run.circuit_id,
            circuit_version=run.circuit_version,
            run_type=getattr(run, "run_type", "statevector") or "statevector",
            status=run.status,
            num_steps=run.num_steps,
            started_at=run.started_at.isoformat(),
            completed_at=run.completed_at.isoformat() if run.completed_at else None,
        )
        for run in runs
    ]


@router.delete("/run/{run_id}")
def delete_simulation_run(
    run_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete a single persisted simulation execution run and its step snapshots."""
    run = repo.get_execution_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail={"error": "RUN_NOT_FOUND", "message": f"Run {run_id} not found"})
    require_circuit_access(db, run.circuit_id, extract_presented_session_id(request))
    ok = repo.delete_execution_run(db, run.circuit_id, run_id)
    if not ok:
        raise HTTPException(status_code=404, detail={"error": "RUN_NOT_FOUND", "message": f"Run {run_id} not found"})
    return {"deleted": True, "run_id": run_id, "circuit_id": run.circuit_id}


@router.delete("/{circuit_id}")
def delete_circuit_simulation_data(
    circuit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Delete all persisted simulation results and execution runs for a circuit inside a project."""
    _ = _authorized_circuit(circuit_id, request, db)
    counts = repo.delete_simulation_data_for_circuit(db, circuit_id)
    return {"deleted": True, "circuit_id": circuit_id, **counts}


# ── Step simulation endpoints ────────────────────────────────────────────────

class StepSimRequest(BaseModel):
    circuit_id: str
    circuit_version: int | None = None


class StepSimResponse(BaseModel):
    run_id: str
    circuit_id: str
    circuit_version: int
    num_steps: int
    steps: list[SimulationResult]


@router.post("/steps", response_model=StepSimResponse)
def run_step_simulation(
    body: StepSimRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> StepSimResponse:
    """Run a step-by-step statevector simulation for a stored circuit."""
    circuit_model = _authorized_circuit(body.circuit_id, request, db)

    if body.circuit_version is not None and circuit_model.version != body.circuit_version:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "VERSION_CONFLICT",
                "message": f"Circuit version mismatch: expected {body.circuit_version}, got {circuit_model.version}",
                "current_version": circuit_model.version,
            },
        )

    run = repo.create_execution_run(
        db, circuit_model.circuit_id, circuit_model.version, run_type="step"
    )
    ws_manager.emit_from_thread(
        circuit_model.circuit_id,
        {
            "type": "simulation_started",
            "circuit_id": circuit_model.circuit_id,
            "run_id": run.run_id,
            "circuit_version": circuit_model.version,
        },
    )

    try:
        circuit = Circuit(**circuit_model.circuit_json)
        step_results = simulate_circuit_steps(circuit)
    except SimulationResourceError as exc:
        repo.update_execution_run(db, run.run_id, status="failed")
        ws_manager.emit_from_thread(
            circuit_model.circuit_id,
            {"type": "simulation_failed", "circuit_id": circuit_model.circuit_id, "error": exc.message},
        )
        raise HTTPException(status_code=exc.http_status, detail={"error": exc.code, "message": exc.message}) from exc
    except Exception as exc:
        repo.update_execution_run(db, run.run_id, status="failed")
        ws_manager.emit_from_thread(
            circuit_model.circuit_id,
            {"type": "simulation_failed", "circuit_id": circuit_model.circuit_id, "error": str(exc)},
        )
        logger.error("Step simulation failed for circuit %s: %s", body.circuit_id, exc)
        raise HTTPException(status_code=500, detail={"error": "SIMULATION_FAILED", "message": str(exc)}) from exc

    for idx, step_result in enumerate(step_results):
        repo.save_step_result(
            db,
            run_id=run.run_id,
            circuit_id=circuit_model.circuit_id,
            circuit_version=circuit_model.version,
            step_index=idx,
            result_json=step_result.model_dump(mode="json"),
        )
        ws_manager.emit_from_thread(
            circuit_model.circuit_id,
            {
                "type": "step_result",
                "circuit_id": circuit_model.circuit_id,
                "run_id": run.run_id,
                "step_index": idx,
                "payload": step_result.model_dump(mode="json"),
            },
        )

    repo.update_execution_run(db, run.run_id, status="completed", num_steps=len(step_results))

    return StepSimResponse(
        run_id=run.run_id,
        circuit_id=circuit_model.circuit_id,
        circuit_version=circuit_model.version,
        num_steps=len(step_results),
        steps=step_results,
    )


@router.get("/steps/{run_id}", response_model=StepSimResponse)
def get_step_results(
    run_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> StepSimResponse:
    """Retrieve all persisted step results for a completed step-simulation run."""
    run = repo.get_execution_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail={"error": "RUN_NOT_FOUND", "message": f"Run {run_id} not found"})
    require_circuit_access(db, run.circuit_id, extract_presented_session_id(request))

    step_records = repo.get_all_step_results(db, run_id)
    steps = [SimulationResult(**r.result_json) for r in step_records]

    return StepSimResponse(
        run_id=run_id,
        circuit_id=run.circuit_id,
        circuit_version=run.circuit_version,
        num_steps=len(steps),
        steps=steps,
    )


@router.get("/steps/{run_id}/{step_index}", response_model=SimulationResult)
def get_single_step(
    run_id: str,
    step_index: int,
    request: Request,
    db: Session = Depends(get_db),
) -> SimulationResult:
    """Return the simulation result for a specific step within a run."""
    run = repo.get_execution_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail={"error": "RUN_NOT_FOUND", "message": f"Run {run_id} not found"})
    require_circuit_access(db, run.circuit_id, extract_presented_session_id(request))

    record = repo.get_step_result(db, run_id, step_index)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "STEP_NOT_FOUND", "message": f"Step {step_index} not found in run {run_id}"},
        )
    return SimulationResult(**record.result_json)


@router.post("/measure", response_model=MeasurementResult)
def run_measurement(
    body: MeasureRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MeasurementResult:
    """Run a sampled measurement of a circuit, persist the run, and broadcast WS event."""
    circuit_model = _authorized_circuit(body.circuit_id, request, db)

    if body.circuit_version is not None and circuit_model.version != body.circuit_version:
        raise HTTPException(
            status_code=409,
            detail={
                "error": "VERSION_CONFLICT",
                "message": f"Circuit version mismatch: expected {body.circuit_version}, got {circuit_model.version}",
            },
        )

    run = repo.create_execution_run(
        db, circuit_model.circuit_id, circuit_model.version, run_type="measurement"
    )
    try:
        circuit = Circuit(**circuit_model.circuit_json)
        meas = measure_circuit(circuit, shots=body.shots)
        meas.run_id = run.run_id
    except SimulationResourceError as exc:
        repo.update_execution_run(db, run.run_id, status="failed")
        raise HTTPException(status_code=exc.http_status, detail={"error": exc.code, "message": exc.message}) from exc
    except ValueError as exc:
        repo.update_execution_run(db, run.run_id, status="failed")
        raise HTTPException(status_code=422, detail={"error": "INVALID_REQUEST", "message": str(exc)}) from exc
    except Exception as exc:
        repo.update_execution_run(db, run.run_id, status="failed")
        logger.error("Measurement failed for circuit %s: %s", body.circuit_id, exc)
        raise HTTPException(status_code=500, detail={"error": "MEASUREMENT_FAILED", "message": str(exc)}) from exc

    repo.update_execution_run(
        db,
        run.run_id,
        status="completed",
        num_steps=1,
        result_json=meas.model_dump(mode="json"),
    )
    ws_manager.emit_from_thread(
        circuit_model.circuit_id,
        {
            "type": "measurement_result",
            "circuit_id": circuit_model.circuit_id,
            "run_id": run.run_id,
            "payload": meas.model_dump(mode="json"),
        },
    )
    return meas


# ── WebSocket endpoint ────────────────────────────────────────────────────────

@router.websocket("/ws/{circuit_id}")
async def websocket_simulation(
    circuit_id: str,
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> None:
    """
    WebSocket endpoint for real-time simulation, circuit updates, agent activity,
    and approval events, guarded by session ownership when circuit is owned.
    """
    circuit_model = repo.get_circuit(db, circuit_id)
    if circuit_model is None:
        await websocket.close(code=1008, reason="Circuit not found")
        return

    ws_session = extract_ws_session_id(websocket)
    if not is_ws_circuit_authorized(db, circuit_id, ws_session):
        await websocket.close(code=1008, reason="Unauthorized or expired session")
        return

    await ws_manager.connect(circuit_id, websocket)
    try:
        result_record = repo.get_latest_simulation(db, circuit_id)
        if result_record is not None:
            sim_result = SimulationResult(**result_record.result_json)
            sim_result.is_stale = result_record.circuit_version != circuit_model.version
            await websocket.send_text(
                json.dumps(
                    {
                        "type": "initial_state",
                        "circuit_id": circuit_id,
                        "payload": sim_result.model_dump(mode="json"),
                    }
                )
            )

        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        ws_manager.disconnect(circuit_id, websocket)
    except Exception:
        ws_manager.disconnect(circuit_id, websocket)
