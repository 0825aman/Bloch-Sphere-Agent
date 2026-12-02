"""
Pydantic data models for simulation results.
Matches the TypeScript types in frontend/src/types/simulation.ts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, Field
import uuid


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ComplexEntry(BaseModel):
    re: float
    im: float


class BlochVector(BaseModel):
    x: float
    y: float
    z: float


class ReducedQubitState(BaseModel):
    qubit_id: str
    bloch_vector: BlochVector
    is_mixed: bool
    purity: float          # Tr(ρ²)
    theta_deg: float
    phi_deg: float
    state_label: str
    density_matrix: Optional[List[List[ComplexEntry]]] = None


class BasisStateAmplitude(BaseModel):
    basis: str
    amplitude_re: float
    amplitude_im: float
    probability: float     # |amplitude|²


class EntanglementInfo(BaseModel):
    is_entangled: bool
    entangled_pairs: List[List[str]]


class SimulationResult(BaseModel):
    simulation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    circuit_id: str
    circuit_version: int
    num_qubits: int
    statevector: List[BasisStateAmplitude]
    per_qubit: List[ReducedQubitState]
    entanglement_info: EntanglementInfo
    density_matrix: Optional[List[List[ComplexEntry]]] = None
    execution_step: Optional[int] = None
    execution_time_ms: Optional[float] = None
    simulator_backend: str = "qiskit_statevector"
    provenance: str = "exact_statevector"
    is_stale: bool = False
    simulated_at: datetime = Field(default_factory=_utcnow)


# ── Multi-qubit simulation request/response (Phase 3) ────────────────────────

class MultiQubitSimRequest(BaseModel):
    """
    Request a full statevector simulation for a circuit stored in the DB.
    circuit_id:      The circuit to simulate.
    circuit_version: Optional optimistic-lock check.  If provided and the
                     circuit's current version doesn't match, a 409 is returned.
    """
    circuit_id: str
    circuit_version: Optional[int] = None


class MultiQubitSimResponse(BaseModel):
    """Full simulation result returned by POST /simulation/run."""
    run_id: str
    simulation_id: str
    circuit_id: str
    circuit_version: int
    result: SimulationResult


# ── Measurement result (Phase 3) ─────────────────────────────────────────────

class MeasurementResult(BaseModel):
    """
    Result from a sampled measurement run (POST /simulation/measure).
    shots:        How many times the circuit was sampled.
    counts:       Measurement outcome → count.  Keys are big-endian bit-strings
                  (e.g. "00", "01", "10", "11") matching the UI qubit ordering.
    probabilities: Outcome → empirical probability (count / shots).
    """
    run_id: str
    circuit_id: str
    circuit_version: int
    shots: int
    counts: dict          # str → int
    probabilities: dict   # str → float
    simulator_backend: str = "qiskit_aer_simulator"
    provenance: str = "sampled_measurement"
    simulated_at: datetime = Field(default_factory=_utcnow)


# ── Single-qubit simulation (Phase 1) ────────────────────────────────────────

class SingleQubitSimRequest(BaseModel):
    """
    Phase 1 endpoint: apply a single gate to a qubit and return the new Bloch state.
    The initial_bloch_vector represents the qubit's current state.
    If omitted, |0⟩ is assumed.
    """
    gate_type: str
    parameters: dict = Field(default_factory=dict)
    initial_bloch_vector: Optional[BlochVector] = None


class SingleQubitSimResponse(BaseModel):
    bloch_vector: BlochVector
    theta_deg: float
    phi_deg: float
    state_label: str
    purity: float
    is_mixed: bool
