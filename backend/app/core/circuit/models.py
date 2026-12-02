"""
Pydantic data models for circuit representation.
Matches the TypeScript types in frontend/src/types/circuit.ts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import uuid


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class InitialState(str, Enum):
    ZERO  = "|0>"
    ONE   = "|1>"
    PLUS  = "|+>"
    MINUS = "|->"


class GateType(str, Enum):
    H       = "H"
    X       = "X"
    Y       = "Y"
    Z       = "Z"
    S       = "S"
    SDG     = "Sdg"
    T       = "T"
    TDG     = "Tdg"
    SX      = "SX"
    SXDG    = "SXdg"
    RX      = "RX"
    RY      = "RY"
    RZ      = "RZ"
    CNOT    = "CNOT"
    CZ      = "CZ"
    SWAP    = "SWAP"
    CCX     = "CCX"
    MEASURE = "Measure"
    I       = "I"
    BARRIER = "Barrier"


class ValidationStatus(str, Enum):
    VALID   = "valid"
    WARNING = "warning"
    ERROR   = "error"


class GateParameter(BaseModel):
    theta: Optional[float] = None
    phi:   Optional[float] = None
    lam:   Optional[float] = None


class GatePosition(BaseModel):
    column: int
    row: int


class Qubit(BaseModel):
    id: str
    index: int
    label: str
    initial_state: InitialState = InitialState.ZERO


class Gate(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: GateType
    targets: List[str]
    controls: List[str] = Field(default_factory=list)
    parameters: GateParameter = Field(default_factory=GateParameter)
    step: int
    position: GatePosition
    validation_status: ValidationStatus = ValidationStatus.VALID
    validation_message: str = ""


class Measurement(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    qubit_id: str
    classical_bit: int
    step: int


class CircuitMetadata(BaseModel):
    author: str = "user"
    tags: List[str] = Field(default_factory=list)
    description: str = ""


class Circuit(BaseModel):
    circuit_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    name: str
    version: int = 1
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)
    num_qubits: int
    qubits: List[Qubit]
    gates: List[Gate] = Field(default_factory=list)
    measurements: List[Measurement] = Field(default_factory=list)
    metadata: CircuitMetadata = Field(default_factory=CircuitMetadata)

    @classmethod
    def empty(cls, project_id: str, name: str, num_qubits: int) -> "Circuit":
        """Create a new empty circuit with the requested number of qubits."""
        qubits = [
            Qubit(id=f"q{i}", index=i, label=f"q[{i}]", initial_state=InitialState.ZERO)
            for i in range(num_qubits)
        ]
        return cls(project_id=project_id, name=name, num_qubits=num_qubits, qubits=qubits)


# ── Validation models ─────────────────────────────────────────────────────────

class ValidationSeverity(str, Enum):
    ERROR   = "error"
    WARNING = "warning"


class ValidationIssue(BaseModel):
    code: str
    severity: ValidationSeverity
    gate_ids: List[str] = Field(default_factory=list)
    qubit_ids: List[str] = Field(default_factory=list)
    message: str
    suggestion: Optional[str] = None


class ValidationResult(BaseModel):
    is_valid: bool
    errors: List[ValidationIssue] = Field(default_factory=list)
    warnings: List[ValidationIssue] = Field(default_factory=list)
