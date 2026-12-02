"""
Circuit mutation service.

Single code path for all circuit modifications.
Used by both REST endpoints (Phase 2) and agent tools (Phase 5).

Every mutation:
  1. Validates the proposed change.
  2. Applies the change to a copy of the circuit.
  3. Persists the before/after snapshots.
  4. Returns the updated circuit and the validation result.
"""

from __future__ import annotations

import copy
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.circuit.models import (
    Circuit,
    Gate,
    GateParameter,
    GatePosition,
    GateType,
    InitialState,
    Measurement,
    Qubit,
    ValidationIssue,
    ValidationResult,
    ValidationSeverity,
)
from app.core.circuit.validator import CircuitValidator
from app.db import repositories as repo


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class CircuitMutationService:
    """
    Applies validated mutations to a Circuit and persists history.

    Usage:
        svc = CircuitMutationService(db)
        circuit, validation = svc.add_gate(circuit, GateType.H, "q0", step=0)
        if validation.is_valid:
            # circuit is updated and persisted
    """

    def __init__(self, db: Session) -> None:
        self._db = db
        self._validator = CircuitValidator()

    # ── Gate mutations ─────────────────────────────────────────────────────────

    def add_gate(
        self,
        circuit: Circuit,
        gate_type: GateType,
        target_qubit_id: str,
        step: int,
        control_qubit_id: Optional[str] = None,
        parameters: Optional[GateParameter] = None,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Add a gate to the circuit at the given step on the given qubit."""
        validation = self._validator.validate_add_gate(
            circuit, gate_type, target_qubit_id, step, control_qubit_id
        )
        if not validation.is_valid:
            return circuit, validation

        mutated = self._copy(circuit)
        new_gate = Gate(
            id=str(uuid.uuid4()),
            type=gate_type,
            targets=[target_qubit_id],
            controls=[control_qubit_id] if control_qubit_id else [],
            parameters=parameters or GateParameter(),
            step=step,
            position=GatePosition(
                column=step,
                row=self._qubit_index(circuit, target_qubit_id),
            ),
        )
        mutated.gates.append(new_gate)
        mutated = self._apply_and_persist(
            circuit, mutated, "ADD_GATE",
            f"Added {gate_type.value} on {target_qubit_id} at step {step}",
            actor,
        )
        # Re-validate the full circuit (may produce warnings)
        full_validation = self._validator.validate(mutated)
        return mutated, full_validation

    def remove_gate(
        self,
        circuit: Circuit,
        gate_id: str,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Remove a gate by its ID."""
        validation = self._validator.validate_remove_gate(circuit, gate_id)
        if not validation.is_valid:
            return circuit, validation

        mutated = self._copy(circuit)
        mutated.gates = [g for g in mutated.gates if g.id != gate_id]
        # Also remove any measurements linked to this gate's qubit at this step
        gate = next(g for g in circuit.gates if g.id == gate_id)
        mutated = self._apply_and_persist(
            circuit, mutated, "REMOVE_GATE",
            f"Removed {gate.type.value} (id={gate_id})",
            actor,
        )
        full_validation = self._validator.validate(mutated)
        return mutated, full_validation

    def move_gate(
        self,
        circuit: Circuit,
        gate_id: str,
        new_step: int,
        new_target_qubit_id: str,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Move a gate to a new column and qubit."""
        gate = next((g for g in circuit.gates if g.id == gate_id), None)
        if gate is None:
            validation = self._validator.validate_remove_gate(circuit, gate_id)
            return circuit, validation

        # Validate the new position
        validation = self._validator.validate_add_gate(
            circuit, gate.type, new_target_qubit_id, new_step,
            gate.controls[0] if gate.controls else None,
        )
        if not validation.is_valid:
            return circuit, validation

        mutated = self._copy(circuit)
        for g in mutated.gates:
            if g.id == gate_id:
                g.targets = [new_target_qubit_id]
                g.step = new_step
                g.position = GatePosition(
                    column=new_step,
                    row=self._qubit_index(circuit, new_target_qubit_id),
                )
                break
        mutated = self._apply_and_persist(
            circuit, mutated, "MOVE_GATE",
            f"Moved gate {gate_id} to step {new_step} on {new_target_qubit_id}",
            actor,
        )
        full_validation = self._validator.validate(mutated)
        return mutated, full_validation

    def replace_gate(
        self,
        circuit: Circuit,
        gate_id: str,
        new_gate_type: GateType,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Replace a gate's type, keeping position and qubit assignments."""
        gate = next((g for g in circuit.gates if g.id == gate_id), None)
        if gate is None:
            validation = self._validator.validate_remove_gate(circuit, gate_id)
            return circuit, validation

        mutated = self._copy(circuit)
        for g in mutated.gates:
            if g.id == gate_id:
                g.type = new_gate_type
                # Clear rotation params if the new type doesn't use them
                from app.core.circuit.validator import _ROTATION_GATES
                if new_gate_type not in _ROTATION_GATES:
                    g.parameters = GateParameter()
                break
        mutated = self._apply_and_persist(
            circuit, mutated, "REPLACE_GATE",
            f"Replaced gate {gate_id} with {new_gate_type.value}",
            actor,
        )
        full_validation = self._validator.validate(mutated)
        return mutated, full_validation

    def update_gate_parameters(
        self,
        circuit: Circuit,
        gate_id: str,
        parameters: GateParameter,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Update the rotation parameters of a gate."""
        gate = next((g for g in circuit.gates if g.id == gate_id), None)
        if gate is None:
            validation = self._validator.validate_remove_gate(circuit, gate_id)
            return circuit, validation

        mutated = self._copy(circuit)
        for g in mutated.gates:
            if g.id == gate_id:
                g.parameters = parameters
                break
        mutated = self._apply_and_persist(
            circuit, mutated, "UPDATE_PARAMS",
            f"Updated parameters of gate {gate_id}",
            actor,
        )
        full_validation = self._validator.validate(mutated)
        return mutated, full_validation

    # ── Qubit mutations ────────────────────────────────────────────────────────

    def add_qubit(
        self,
        circuit: Circuit,
        label: Optional[str] = None,
        initial_state: InitialState = InitialState.ZERO,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Append a new qubit to the circuit."""
        mutated = self._copy(circuit)
        new_index = len(mutated.qubits)
        qubit_id = f"q{new_index}"
        # Ensure unique ID
        existing_ids = {q.id for q in mutated.qubits}
        while qubit_id in existing_ids:
            new_index += 1
            qubit_id = f"q{new_index}"

        new_qubit = Qubit(
            id=qubit_id,
            index=new_index,
            label=label or f"q[{new_index}]",
            initial_state=initial_state,
        )
        mutated.qubits.append(new_qubit)
        mutated.num_qubits = len(mutated.qubits)
        mutated = self._apply_and_persist(
            circuit, mutated, "ADD_QUBIT",
            f"Added qubit {qubit_id}",
            actor,
        )
        return mutated, ValidationResult(is_valid=True)

    def remove_qubit(
        self,
        circuit: Circuit,
        qubit_id: str,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Remove a qubit and its associated gates."""
        validation = self._validator.validate_remove_qubit(circuit, qubit_id)
        if not validation.is_valid:
            return circuit, validation

        mutated = self._copy(circuit)
        mutated.qubits = [q for q in mutated.qubits if q.id != qubit_id]
        # Re-index qubits
        for i, q in enumerate(mutated.qubits):
            q.index = i
        mutated.num_qubits = len(mutated.qubits)
        mutated = self._apply_and_persist(
            circuit, mutated, "REMOVE_QUBIT",
            f"Removed qubit {qubit_id}",
            actor,
        )
        return mutated, ValidationResult(is_valid=True)

    def rename_circuit(
        self,
        circuit: Circuit,
        new_name: str,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Rename the circuit."""
        mutated = self._copy(circuit)
        mutated.name = new_name.strip()
        mutated = self._apply_and_persist(
            circuit, mutated, "RENAME",
            f"Renamed circuit to '{new_name}'",
            actor,
        )
        return mutated, ValidationResult(is_valid=True)

    def connect_controlled_gate(
        self,
        circuit: Circuit,
        gate_id: str,
        control_qubit_id: str,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Update or wire the control qubit of an existing controlled gate."""
        mutated = self._copy(circuit)
        target_gate = next((g for g in mutated.gates if g.id == gate_id), None)
        if target_gate is None:
            return circuit, ValidationResult(
                is_valid=False,
                errors=[
                    ValidationIssue(
                        code="GATE_NOT_FOUND",
                        severity=ValidationSeverity.ERROR,
                        gate_ids=[gate_id],
                        message=f"Gate '{gate_id}' not found.",
                    )
                ],
            )
        target_gate.controls = [control_qubit_id]
        validation = self._validator.validate(mutated)
        if not validation.is_valid:
            return circuit, validation
        mutated = self._apply_and_persist(
            circuit,
            mutated,
            "CONNECT_CONTROL",
            f"Connected control qubit {control_qubit_id} to {target_gate.type.value} gate",
            actor,
        )
        return mutated, validation

    def clear_gates(
        self,
        circuit: Circuit,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]:
        """Clear all gates from the circuit while preserving qubits and history."""
        mutated = self._copy(circuit)
        gate_count = len(mutated.gates)
        mutated.gates = []
        mutated = self._apply_and_persist(
            circuit,
            mutated,
            "CLEAR_GATES",
            f"Cleared {gate_count} gate(s) from circuit",
            actor,
        )
        return mutated, ValidationResult(is_valid=True)

    def apply_prevalidated_circuit(
        self,
        current: Circuit,
        proposed: Circuit,
        action: str,
        summary: str,
        actor: str = "agent",
    ) -> tuple[Circuit, ValidationResult]:
        """
        Validate a proposed full-circuit snapshot and commit it cleanly through
        the canonical mutation ledger, incrementing version from current.version.
        """
        data = proposed.model_dump(mode="json")
        mutated = Circuit.model_validate(copy.deepcopy(data))
        mutated.circuit_id = current.circuit_id
        mutated.project_id = current.project_id
        mutated.version = current.version + 1
        mutated.updated_at = _utcnow()

        validation = self._validator.validate(mutated)
        if not validation.is_valid:
            return current, validation

        persisted = self._apply_and_persist(current, mutated, action, summary, actor)
        return persisted, validation

    def restore_version(
        self,
        circuit_id: str,
        target_version: int,
        actor: str = "user",
    ) -> tuple[Optional[Circuit], Optional[str]]:
        """
        Non-destructively restore an earlier version of a circuit by creating a
        new head version (current_version + 1) while preserving full audit history.
        """
        model = repo.get_circuit(self._db, circuit_id)
        if model is None:
            return None, f"Circuit '{circuit_id}' not found."

        current = Circuit.model_validate(model.circuit_json)
        if target_version == current.version:
            return None, f"Circuit is already at version v{target_version}."

        snapshot = repo.get_circuit_snapshot_by_version(self._db, circuit_id, target_version)
        if snapshot is None:
            return None, f"Historical snapshot for version v{target_version} not found."

        restored_template = Circuit.model_validate(copy.deepcopy(snapshot))
        persisted, validation = self.apply_prevalidated_circuit(
            current=current,
            proposed=restored_template,
            action="RESTORE_VERSION",
            summary=f"Restored circuit state from v{target_version} (created v{current.version + 1})",
            actor=actor,
        )
        if not validation.is_valid:
            return None, "; ".join(e.message for e in validation.errors)
        return persisted, None

    # ── History ────────────────────────────────────────────────────────────────

    def undo(self, circuit_id: str) -> Optional[Circuit]:
        """Revert to the circuit state before the most recent mutation."""
        model = repo.get_circuit(self._db, circuit_id)
        if model is None:
            return None

        current_version = model.version
        snapshot = repo.get_previous_snapshot(self._db, circuit_id, current_version)
        if snapshot is None:
            return None  # Nothing to undo

        circuit = Circuit.model_validate(snapshot)
        repo.update_circuit(self._db, circuit_id, snapshot, current_version - 1)
        return circuit

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _copy(self, circuit: Circuit) -> Circuit:
        """Return a deep copy of the circuit with an incremented version."""
        data = circuit.model_dump(mode="json")
        c = Circuit.model_validate(copy.deepcopy(data))
        c.version = circuit.version + 1
        c.updated_at = _utcnow()
        return c

    def _apply_and_persist(
        self,
        original: Circuit,
        mutated: Circuit,
        action: str,
        summary: str,
        actor: str,
    ) -> Circuit:
        """Persist the mutation history and update the circuit record."""
        repo.save_mutation(
            db=self._db,
            circuit_id=original.circuit_id,
            from_version=original.version,
            to_version=mutated.version,
            action=action,
            actor=actor,
            summary=summary,
            before_json=original.model_dump(mode="json"),
            after_json=mutated.model_dump(mode="json"),
        )
        repo.update_circuit(
            self._db,
            original.circuit_id,
            mutated.model_dump(mode="json"),
            mutated.version,
        )
        return mutated

    def _qubit_index(self, circuit: Circuit, qubit_id: str) -> int:
        for q in circuit.qubits:
            if q.id == qubit_id:
                return q.index
        return 0
