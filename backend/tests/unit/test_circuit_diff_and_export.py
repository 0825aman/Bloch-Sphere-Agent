"""Unit tests for Phase 5 semantic circuit diff, extended validation, and exporters."""

from __future__ import annotations

import json

from app.core.circuit.diff import compute_circuit_diff
from app.core.circuit.exporter import (
    export_circuit_payload,
    export_execution_report,
    export_simulation_payload,
)
from app.core.circuit.models import (
    Circuit,
    Gate,
    GateParameter,
    GatePosition,
    GateType,
    InitialState,
)
from app.core.circuit.validator import CircuitValidator


def _sample_bell_circuit() -> Circuit:
    c = Circuit.empty(project_id="proj-1", name="Bell Demo", num_qubits=2)
    c.version = 1
    c.gates.append(
        Gate(
            id="g-h0",
            type=GateType.H,
            targets=["q0"],
            controls=[],
            step=0,
            position=GatePosition(column=0, row=0),
        )
    )
    c.gates.append(
        Gate(
            id="g-cx0",
            type=GateType.CNOT,
            targets=["q1"],
            controls=["q0"],
            step=1,
            position=GatePosition(column=1, row=1),
        )
    )
    return c


def test_semantic_circuit_diff_detects_gate_param_wiring_and_qubit_changes():
    before = _sample_bell_circuit()
    after = Circuit.model_validate(before.model_dump(mode="json"))
    after.version = 2
    after.qubits[0].initial_state = InitialState.PLUS
    # Remove CNOT, modify H step, add RZ gate
    after.gates = [
        Gate(
            id="g-h0",
            type=GateType.H,
            targets=["q0"],
            controls=[],
            step=1,
            position=GatePosition(column=1, row=0),
        ),
        Gate(
            id="g-rz0",
            type=GateType.RZ,
            targets=["q1"],
            controls=[],
            parameters=GateParameter(theta=1.5708),
            step=2,
            position=GatePosition(column=2, row=1),
        ),
    ]

    diff = compute_circuit_diff(before, after)
    assert diff["from_version"] == 1
    assert diff["to_version"] == 2
    assert len(diff["added_gates"]) == 1
    assert diff["added_gates"][0]["type"] == "RZ"
    assert len(diff["removed_gates"]) == 1
    assert diff["removed_gates"][0]["type"] == "CNOT"
    assert len(diff["modified_gates"]) == 1
    assert "step 0 -> 1" in diff["modified_gates"][0]["changes"]
    assert len(diff["qubit_changes"]["reconfigured"]) == 1
    assert "initial_state |0> -> |+>" in diff["qubit_changes"]["reconfigured"][0]["changes"]


def test_extended_validator_flags_post_measurement_and_noop_rotations():
    c = Circuit.empty(project_id="p1", name="Val Test", num_qubits=2)
    c.gates.append(
        Gate(
            id="g-m",
            type=GateType.MEASURE,
            targets=["q0"],
            step=0,
            position=GatePosition(column=0, row=0),
        )
    )
    c.gates.append(
        Gate(
            id="g-rx",
            type=GateType.RX,
            targets=["q0"],
            parameters=GateParameter(theta=0.0),
            step=1,
            position=GatePosition(column=1, row=0),
        )
    )
    res = CircuitValidator().validate(c)
    assert res.is_valid is True
    codes = {w.code for w in res.warnings}
    assert "GATE_AFTER_MEASUREMENT" in codes
    assert "NOOP_ROTATION_ANGLE" in codes


def test_openqasm2_openqasm3_and_report_exports_with_conversion_warnings():
    c = _sample_bell_circuit()
    c.qubits[0].initial_state = InitialState.PLUS
    c.gates.append(
        Gate(
            id="g-m0",
            type=GateType.MEASURE,
            targets=["q0"],
            step=2,
            position=GatePosition(column=2, row=0),
        )
    )
    c.gates.append(
        Gate(
            id="g-m1",
            type=GateType.MEASURE,
            targets=["q1"],
            step=2,
            position=GatePosition(column=2, row=1),
        )
    )

    qasm2_exp = export_circuit_payload(c, "openqasm2")
    assert "OPENQASM 2.0;" in qasm2_exp["content"]
    assert "cx q[0],q[1];" in qasm2_exp["content"]
    assert any("initial states" in w.lower() for w in qasm2_exp["warnings"])

    qasm3_exp = export_circuit_payload(c, "openqasm3")
    assert "OPENQASM 3.0;" in qasm3_exp["content"]
    assert qasm3_exp["filename"].endswith(".qasm")

    json_exp = export_circuit_payload(c, "json")
    parsed = json.loads(json_exp["content"])
    assert parsed["circuit"]["name"] == "Bell Demo"

    sim_mock = {
        "circuit_version": 1,
        "provenance": "exact_statevector",
        "simulator_backend": "qiskit_aer_statevector",
        "statevector": [
            {"basis": "|00⟩", "amplitude_re": 0.7071, "amplitude_im": 0.0, "probability": 0.5}
        ],
        "per_qubit": [
            {"qubit_id": "q0", "purity": 0.5, "bloch_vector": {"x": 0.0, "y": 0.0, "z": 0.0}}
        ],
        "entanglement_info": {"is_entangled": True, "entangled_pairs": [["q0", "q1"]]},
    }
    csv_exp = export_simulation_payload(
        c,
        "csv",
        sim_result=sim_mock,
        measurement_result={"shots": 100, "counts": {"|00⟩": 51}},
    )
    assert "exact_statevector" in csv_exp["content"]
    assert "sampled_measurement" in csv_exp["content"]

    report_exp = export_execution_report(
        c,
        "markdown",
        validation=CircuitValidator().validate(c),
        sim_result=sim_mock,
    )
    assert "# QubitLab Execution Report" in report_exp["content"]
    assert "```text" in report_exp["content"]
    assert "exact_statevector" in report_exp["content"]
