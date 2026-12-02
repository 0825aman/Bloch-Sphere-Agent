"""
Circuit validation engine.

Validates circuit structure at multiple levels:
  - Qubit reference integrity
  - Control/target constraints
  - Gate parameter requirements
  - Potential intent issues (warnings)

Returns ValidationResult with separate error and warning lists.
"""

from __future__ import annotations

import math
from typing import Optional

from app.core.circuit.models import (
    Circuit,
    Gate,
    GateType,
    GateParameter,
    ValidationIssue,
    ValidationResult,
    ValidationSeverity,
)

# Gates that require a rotation parameter (theta)
_ROTATION_GATES = {GateType.RX, GateType.RY, GateType.RZ}

# Gates that require exactly one control qubit
_SINGLE_CONTROL_GATES = {GateType.CNOT, GateType.CZ}

# Gates that require exactly two target qubits (no controls)
_TWO_TARGET_GATES = {GateType.SWAP}

# Toffoli (CCX) requires exactly two controls and one target
_TOFFOLI_GATES = {GateType.CCX}

# Pairs that may cancel each other — warn if adjacent on same qubit
_CANCELLING_PAIRS = {
    (GateType.X, GateType.X),
    (GateType.Y, GateType.Y),
    (GateType.Z, GateType.Z),
    (GateType.H, GateType.H),
    (GateType.S, GateType.SDG),
    (GateType.SDG, GateType.S),
    (GateType.T, GateType.TDG),
    (GateType.TDG, GateType.T),
    (GateType.SX, GateType.SXDG),
    (GateType.SXDG, GateType.SX),
}


class CircuitValidator:
    """Stateless validator — creates a new instance per validation call is fine."""

    # ── Public API ─────────────────────────────────────────────────────────────

    def validate(self, circuit: Circuit) -> ValidationResult:
        """Full structural validation of the circuit."""
        errors: list[ValidationIssue] = []
        warnings: list[ValidationIssue] = []

        qubit_ids = {q.id for q in circuit.qubits}

        for gate in circuit.gates:
            self._validate_gate(gate, qubit_ids, errors, warnings)

        # Circuit-level warnings
        self._check_cancelling_pairs(circuit, warnings)
        self._check_gates_after_measurement(circuit, warnings)

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )

    def validate_add_gate(
        self,
        circuit: Circuit,
        gate_type: GateType,
        target_qubit_id: str,
        step: int,
        control_qubit_id: Optional[str] = None,
        additional_target_qubit_id: Optional[str] = None,
    ) -> ValidationResult:
        """Pre-flight check before adding a gate."""
        errors: list[ValidationIssue] = []
        warnings: list[ValidationIssue] = []

        qubit_ids = {q.id for q in circuit.qubits}

        if target_qubit_id not in qubit_ids:
            errors.append(ValidationIssue(
                code="INVALID_QUBIT_REFERENCE",
                severity=ValidationSeverity.ERROR,
                qubit_ids=[target_qubit_id],
                message=f"Target qubit '{target_qubit_id}' does not exist in this circuit.",
                suggestion="Add the qubit first or select an existing qubit.",
            ))

        if control_qubit_id is not None:
            if control_qubit_id not in qubit_ids:
                errors.append(ValidationIssue(
                    code="INVALID_QUBIT_REFERENCE",
                    severity=ValidationSeverity.ERROR,
                    qubit_ids=[control_qubit_id],
                    message=f"Control qubit '{control_qubit_id}' does not exist in this circuit.",
                ))
            elif control_qubit_id == target_qubit_id:
                errors.append(ValidationIssue(
                    code="CONTROL_EQUALS_TARGET",
                    severity=ValidationSeverity.ERROR,
                    qubit_ids=[control_qubit_id, target_qubit_id],
                    message="Control qubit and target qubit must be different.",
                    suggestion="Choose a different qubit for the control.",
                ))

        if gate_type in _SINGLE_CONTROL_GATES and control_qubit_id is None:
            errors.append(ValidationIssue(
                code="MISSING_CONTROL_QUBIT",
                severity=ValidationSeverity.ERROR,
                message=f"Gate '{gate_type.value}' requires a control qubit.",
                suggestion="Specify a control qubit.",
            ))

        if gate_type in _TOFFOLI_GATES and control_qubit_id is None:
            errors.append(ValidationIssue(
                code="MISSING_CONTROL_QUBIT",
                severity=ValidationSeverity.ERROR,
                message="CCX (Toffoli) requires two control qubits.",
            ))

        if step < 0:
            errors.append(ValidationIssue(
                code="INVALID_STEP",
                severity=ValidationSeverity.ERROR,
                message=f"Step must be >= 0, got {step}.",
            ))

        return ValidationResult(is_valid=len(errors) == 0, errors=errors, warnings=warnings)

    def validate_remove_gate(self, circuit: Circuit, gate_id: str) -> ValidationResult:
        """Check the gate exists before removal."""
        gate_ids = {g.id for g in circuit.gates}
        if gate_id not in gate_ids:
            return ValidationResult(
                is_valid=False,
                errors=[ValidationIssue(
                    code="GATE_NOT_FOUND",
                    severity=ValidationSeverity.ERROR,
                    gate_ids=[gate_id],
                    message=f"Gate '{gate_id}' does not exist in this circuit.",
                )],
            )
        return ValidationResult(is_valid=True)

    def validate_remove_qubit(self, circuit: Circuit, qubit_id: str) -> ValidationResult:
        """Prevent removing a qubit that is referenced by existing gates."""
        errors: list[ValidationIssue] = []

        qubit_ids = {q.id for q in circuit.qubits}
        if qubit_id not in qubit_ids:
            errors.append(ValidationIssue(
                code="QUBIT_NOT_FOUND",
                severity=ValidationSeverity.ERROR,
                qubit_ids=[qubit_id],
                message=f"Qubit '{qubit_id}' does not exist in this circuit.",
            ))
            return ValidationResult(is_valid=False, errors=errors)

        # Find gates referencing this qubit
        referencing_gate_ids = [
            g.id for g in circuit.gates
            if qubit_id in g.targets or qubit_id in g.controls
        ]
        if referencing_gate_ids:
            errors.append(ValidationIssue(
                code="QUBIT_IN_USE",
                severity=ValidationSeverity.ERROR,
                qubit_ids=[qubit_id],
                gate_ids=referencing_gate_ids,
                message=f"Cannot remove qubit '{qubit_id}': {len(referencing_gate_ids)} gate(s) reference it.",
                suggestion="Remove or move the gates referencing this qubit first.",
            ))

        return ValidationResult(is_valid=len(errors) == 0, errors=errors)

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _validate_gate(
        self,
        gate: Gate,
        qubit_ids: set[str],
        errors: list[ValidationIssue],
        warnings: list[ValidationIssue],
    ) -> None:
        # All referenced qubits must exist
        for qid in gate.targets + gate.controls:
            if qid not in qubit_ids:
                errors.append(ValidationIssue(
                    code="INVALID_QUBIT_REFERENCE",
                    severity=ValidationSeverity.ERROR,
                    gate_ids=[gate.id],
                    qubit_ids=[qid],
                    message=f"Gate '{gate.type.value}' references unknown qubit '{qid}'.",
                ))

        # Control must differ from target
        for ctrl in gate.controls:
            if ctrl in gate.targets:
                errors.append(ValidationIssue(
                    code="CONTROL_EQUALS_TARGET",
                    severity=ValidationSeverity.ERROR,
                    gate_ids=[gate.id],
                    qubit_ids=[ctrl],
                    message=f"Gate '{gate.type.value}' has control qubit equal to target qubit.",
                    suggestion="Control and target qubits must be different.",
                ))

        # Rotation gates need finite theta (and warn on 0-angle identity rotations)
        if gate.type in _ROTATION_GATES:
            if gate.parameters.theta is None or not math.isfinite(gate.parameters.theta):
                errors.append(ValidationIssue(
                    code="MISSING_ROTATION_PARAMETER",
                    severity=ValidationSeverity.ERROR,
                    gate_ids=[gate.id],
                    message=f"Gate '{gate.type.value}' requires a finite rotation angle (theta).",
                    suggestion="Set a rotation angle (e.g. π/2 = 1.5708).",
                ))
            elif abs(gate.parameters.theta) < 1e-12:
                warnings.append(ValidationIssue(
                    code="NOOP_ROTATION_ANGLE",
                    severity=ValidationSeverity.WARNING,
                    gate_ids=[gate.id],
                    message=f"Gate '{gate.type.value}' has theta=0 and acts as an identity operation.",
                ))

        for pname in ("phi", "lam"):
            pval = getattr(gate.parameters, pname)
            if pval is not None and not math.isfinite(pval):
                errors.append(ValidationIssue(
                    code="INVALID_GATE_PARAMETER",
                    severity=ValidationSeverity.ERROR,
                    gate_ids=[gate.id],
                    message=f"Gate '{gate.type.value}' has non-finite parameter '{pname}'.",
                ))

        # Controlled gates need at least one control
        if gate.type in _SINGLE_CONTROL_GATES and len(gate.controls) == 0:
            errors.append(ValidationIssue(
                code="MISSING_CONTROL_QUBIT",
                severity=ValidationSeverity.ERROR,
                gate_ids=[gate.id],
                message=f"Gate '{gate.type.value}' requires a control qubit.",
            ))

        # Two-qubit SWAP requires 2 distinct targets and 0 controls
        if gate.type in _TWO_TARGET_GATES:
            if len(gate.targets) != 2 or len(set(gate.targets)) != 2:
                errors.append(ValidationIssue(
                    code="INVALID_SWAP_TARGETS",
                    severity=ValidationSeverity.ERROR,
                    gate_ids=[gate.id],
                    message="SWAP gate requires two distinct target qubits.",
                ))
            if len(gate.controls) > 0:
                errors.append(ValidationIssue(
                    code="UNEXPECTED_CONTROL_QUBIT",
                    severity=ValidationSeverity.ERROR,
                    gate_ids=[gate.id],
                    message="SWAP gate cannot have control qubits.",
                ))

        # Toffoli (CCX) requires 2 distinct controls and 1 target
        if gate.type in _TOFFOLI_GATES:
            if len(gate.controls) != 2 or len(set(gate.controls)) != 2 or len(gate.targets) != 1:
                errors.append(ValidationIssue(
                    code="INVALID_CCX_QUBITS",
                    severity=ValidationSeverity.ERROR,
                    gate_ids=[gate.id],
                    message="CCX (Toffoli) gate requires 2 distinct control qubits and 1 target qubit.",
                ))

    def _check_cancelling_pairs(self, circuit: Circuit, warnings: list[ValidationIssue]) -> None:
        """Warn when two adjacent gates on the same qubit cancel each other."""
        # Build per-qubit gate sequence ordered by step
        from collections import defaultdict
        qubit_gates: dict[str, list[Gate]] = defaultdict(list)
        for gate in circuit.gates:
            for target in gate.targets:
                qubit_gates[target].append(gate)

        for qubit_id, gates in qubit_gates.items():
            sorted_gates = sorted(gates, key=lambda g: g.step)
            for i in range(len(sorted_gates) - 1):
                g1, g2 = sorted_gates[i], sorted_gates[i + 1]
                if g1.step == g2.step - 1 or g1.step == g2.step:
                    pair = (g1.type, g2.type)
                    if pair in _CANCELLING_PAIRS:
                        warnings.append(ValidationIssue(
                            code="CANCELLING_GATES",
                            severity=ValidationSeverity.WARNING,
                            gate_ids=[g1.id, g2.id],
                            qubit_ids=[qubit_id],
                            message=(
                                f"Gates '{g1.type.value}' and '{g2.type.value}' on qubit "
                                f"'{qubit_id}' are likely to cancel each other."
                            ),
                            suggestion="Remove one gate if cancellation is unintended.",
                        ))

    def _check_gates_after_measurement(self, circuit: Circuit, warnings: list[ValidationIssue]) -> None:
        """Warn when unitary gates appear after a measurement on the same qubit."""
        measure_steps: dict[str, int] = {}
        for gate in sorted(circuit.gates, key=lambda g: g.step):
            if gate.type == GateType.MEASURE:
                for qid in gate.targets:
                    measure_steps[qid] = min(measure_steps.get(qid, gate.step), gate.step)
        for gate in circuit.gates:
            if gate.type in (GateType.MEASURE, GateType.BARRIER):
                continue
            for qid in gate.targets + gate.controls:
                if qid in measure_steps and gate.step > measure_steps[qid]:
                    warnings.append(ValidationIssue(
                        code="GATE_AFTER_MEASUREMENT",
                        severity=ValidationSeverity.WARNING,
                        gate_ids=[gate.id],
                        qubit_ids=[qid],
                        message=(
                            f"Gate '{gate.type.value}' at step {gate.step} acts on qubit '{qid}' "
                            f"after measurement at step {measure_steps[qid]}."
                        ),
                        suggestion="Move measurement gates to the end of the circuit for clean readout.",
                    ))
                    break
