"""
Unit tests for CircuitValidator.
"""

import pytest
from app.core.circuit.models import (
    Circuit,
    Gate,
    GateParameter,
    GatePosition,
    GateType,
    Qubit,
    InitialState,
    ValidationSeverity,
)
from app.core.circuit.validator import CircuitValidator


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_circuit(num_qubits: int = 2) -> Circuit:
    return Circuit.empty(project_id="p1", name="test", num_qubits=num_qubits)


def _make_gate(
    gate_type: GateType,
    target: str,
    step: int = 0,
    controls: list[str] | None = None,
    theta: float | None = None,
) -> Gate:
    return Gate(
        type=gate_type,
        targets=[target],
        controls=controls or [],
        parameters=GateParameter(theta=theta),
        step=step,
        position=GatePosition(column=step, row=0),
    )


# ── Full circuit validation ───────────────────────────────────────────────────

class TestCircuitValidator:
    def test_empty_circuit_is_valid(self):
        circuit = _make_circuit()
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is True
        assert result.errors == []
        assert result.warnings == []

    def test_valid_h_gate_on_q0(self):
        circuit = _make_circuit()
        circuit.gates.append(_make_gate(GateType.H, "q0", step=0))
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is True

    def test_invalid_qubit_reference_is_error(self):
        circuit = _make_circuit()
        circuit.gates.append(_make_gate(GateType.X, "q99", step=0))
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is False
        assert any(e.code == "INVALID_QUBIT_REFERENCE" for e in result.errors)

    def test_control_equals_target_is_error(self):
        circuit = _make_circuit()
        gate = _make_gate(GateType.CNOT, "q0", step=0, controls=["q0"])
        circuit.gates.append(gate)
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is False
        assert any(e.code == "CONTROL_EQUALS_TARGET" for e in result.errors)

    def test_cnot_without_control_is_error(self):
        circuit = _make_circuit()
        gate = _make_gate(GateType.CNOT, "q1", step=0, controls=[])
        circuit.gates.append(gate)
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is False
        assert any(e.code == "MISSING_CONTROL_QUBIT" for e in result.errors)

    def test_rx_gate_without_theta_is_error(self):
        circuit = _make_circuit()
        gate = _make_gate(GateType.RX, "q0", step=0, theta=None)
        circuit.gates.append(gate)
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is False
        assert any(e.code == "MISSING_ROTATION_PARAMETER" for e in result.errors)

    def test_rx_gate_with_theta_is_valid(self):
        circuit = _make_circuit()
        gate = _make_gate(GateType.RX, "q0", step=0, theta=1.5708)
        circuit.gates.append(gate)
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is True

    def test_valid_cnot(self):
        circuit = _make_circuit()
        gate = _make_gate(GateType.CNOT, "q1", step=0, controls=["q0"])
        circuit.gates.append(gate)
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is True

    def test_bell_state_circuit_is_valid(self):
        circuit = _make_circuit(2)
        circuit.gates.append(_make_gate(GateType.H, "q0", step=0))
        circuit.gates.append(_make_gate(GateType.CNOT, "q1", step=1, controls=["q0"]))
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is True
        assert result.errors == []

    def test_cancelling_x_gates_produce_warning(self):
        circuit = _make_circuit()
        circuit.gates.append(_make_gate(GateType.X, "q0", step=0))
        circuit.gates.append(_make_gate(GateType.X, "q0", step=1))
        result = CircuitValidator().validate(circuit)
        assert result.is_valid is True  # warning, not error
        assert any(w.code == "CANCELLING_GATES" for w in result.warnings)

    def test_cancelling_s_sdg_produce_warning(self):
        circuit = _make_circuit()
        circuit.gates.append(_make_gate(GateType.S, "q0", step=0))
        circuit.gates.append(_make_gate(GateType.SDG, "q0", step=1))
        result = CircuitValidator().validate(circuit)
        assert any(w.code == "CANCELLING_GATES" for w in result.warnings)


class TestValidateAddGate:
    def test_valid_h_on_q0(self):
        circuit = _make_circuit()
        result = CircuitValidator().validate_add_gate(circuit, GateType.H, "q0", step=0)
        assert result.is_valid is True

    def test_invalid_target_qubit(self):
        circuit = _make_circuit()
        result = CircuitValidator().validate_add_gate(circuit, GateType.H, "q99", step=0)
        assert result.is_valid is False
        assert any(e.code == "INVALID_QUBIT_REFERENCE" for e in result.errors)

    def test_control_equals_target(self):
        circuit = _make_circuit()
        result = CircuitValidator().validate_add_gate(
            circuit, GateType.CNOT, "q0", step=0, control_qubit_id="q0"
        )
        assert result.is_valid is False
        assert any(e.code == "CONTROL_EQUALS_TARGET" for e in result.errors)

    def test_negative_step_is_error(self):
        circuit = _make_circuit()
        result = CircuitValidator().validate_add_gate(circuit, GateType.H, "q0", step=-1)
        assert result.is_valid is False
        assert any(e.code == "INVALID_STEP" for e in result.errors)

    def test_cnot_missing_control(self):
        circuit = _make_circuit()
        result = CircuitValidator().validate_add_gate(circuit, GateType.CNOT, "q1", step=0)
        assert result.is_valid is False
        assert any(e.code == "MISSING_CONTROL_QUBIT" for e in result.errors)


class TestValidateRemoveQubit:
    def test_qubit_in_use_is_error(self):
        circuit = _make_circuit()
        circuit.gates.append(_make_gate(GateType.H, "q0", step=0))
        result = CircuitValidator().validate_remove_qubit(circuit, "q0")
        assert result.is_valid is False
        assert any(e.code == "QUBIT_IN_USE" for e in result.errors)

    def test_qubit_not_in_use_is_valid(self):
        circuit = _make_circuit()
        # q1 has no gates
        result = CircuitValidator().validate_remove_qubit(circuit, "q1")
        assert result.is_valid is True

    def test_nonexistent_qubit_is_error(self):
        circuit = _make_circuit()
        result = CircuitValidator().validate_remove_qubit(circuit, "q99")
        assert result.is_valid is False
        assert any(e.code == "QUBIT_NOT_FOUND" for e in result.errors)
