"""Unit tests for all 10 Phase 4 read-only agent tools."""

from __future__ import annotations

import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.agent.tools import create_agent_tools
from app.core.circuit.models import Circuit, Gate, GateParameter, GatePosition, GateType
from app.core.circuit.mutations import CircuitMutationService
from app.db import repositories as repo
from app.db.database import Base

TEST_DB_URL = "sqlite:///:memory:"


@pytest.fixture
def db():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def bell_circuit(db):
    proj = repo.create_project(db, "ToolTest")
    c = Circuit.empty(project_id=proj.project_id, name="Bell", num_qubits=2)
    row = repo.create_circuit(db, proj.project_id, c.name, c.model_dump(mode="json"))
    c.circuit_id = row.circuit_id
    repo.update_circuit(db, row.circuit_id, c.model_dump(mode="json"), 1)

    svc = CircuitMutationService(db)
    c, _ = svc.add_gate(c, GateType.H, "q0", step=0)
    c, _ = svc.add_gate(c, GateType.CNOT, "q1", step=1, control_qubit_id="q0")
    return c


def _tool_map(db):
    return {t.name: t for t in create_agent_tools(db)}


def test_inspect_circuit_tool(db, bell_circuit):
    t = _tool_map(db)["inspect_circuit"]
    data = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id, "include_gate_details": True}))
    assert data["circuit_id"] == bell_circuit.circuit_id
    assert data["circuit_version"] == 3
    assert data["num_qubits"] == 2
    assert data["num_gates"] == 2
    assert data["gate_sequence"] == ["H(q0)", "CNOT(q0→q1)"]
    assert data["validation_status"] == "valid"
    assert len(data["gates"]) == 2


def test_get_circuit_version_tool(db, bell_circuit):
    t = _tool_map(db)["get_circuit_version"]
    data = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id}))
    assert data["circuit_id"] == bell_circuit.circuit_id
    assert data["version"] == 3
    assert data["name"] == "Bell"


def test_get_quantum_state_tool_computes_real_bell_state(db, bell_circuit):
    t = _tool_map(db)["get_quantum_state"]
    data = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id, "max_basis_states": 8}))
    assert data["is_entangled"] is True
    probs = {s["basis"]: s["probability"] for s in data["top_basis_states"]}
    assert abs(probs["|00⟩"] - 0.5) < 1e-4
    assert abs(probs["|11⟩"] - 0.5) < 1e-4


def test_inspect_selected_qubit_tool(db, bell_circuit):
    t = _tool_map(db)["inspect_selected_qubit"]
    data = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id, "qubit_id": "q0"}))
    assert data["qubit_id"] == "q0"
    assert data["is_mixed"] is True
    assert abs(data["purity"] - 0.5) < 1e-4
    assert abs(data["bloch_vector"]["x"]) < 1e-4
    assert abs(data["bloch_vector"]["z"]) < 1e-4


def test_inspect_bloch_sphere_tool(db, bell_circuit):
    t = _tool_map(db)["inspect_bloch_sphere"]
    data = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id, "qubit_id": "q1"}))
    assert data["qubit_id"] == "q1"
    assert abs(data["purity"] - 0.5) < 1e-4
    assert "entanglement" in data["interpretation"].lower()


def test_get_measurement_probabilities_tool(db, bell_circuit):
    t = _tool_map(db)["get_measurement_probabilities"]
    data = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id}))
    assert data["total_states"] == 4
    probs = {s["label"]: s["probability"] for s in data["basis_states"]}
    assert abs(probs["|00⟩"] - 0.5) < 1e-4
    assert abs(probs["|11⟩"] - 0.5) < 1e-4


def test_explain_gate_operation_tool(db):
    t = _tool_map(db)["explain_gate_operation"]
    data = json.loads(t.invoke({"gate_type": "H"}))
    assert "Hadamard" in data["gate_name"]
    assert "[[1, 1], [1, -1]]" in data["matrix_repr"]

    # Alias and parameter check
    rx = json.loads(t.invoke({"gate_type": "RX", "parameters": {"theta": 1.5707963}}))
    assert rx["gate_type"] == "RX"
    assert rx["angle_deg"] == 90.0


def test_explain_simulation_result_tool(db, bell_circuit):
    t = _tool_map(db)["explain_simulation_result"]
    data = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id, "focus": "entanglement"}))
    assert data["entanglement_info"]["is_entangled"] is True
    assert len(data["observations"]) >= 1


def test_validate_circuit_tool(db, bell_circuit):
    t = _tool_map(db)["validate_circuit"]
    data = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id}))
    assert data["is_valid"] is True
    assert data["errors"] == []


def test_simulate_circuit_tool_and_version_conflict(db, bell_circuit):
    t = _tool_map(db)["simulate_circuit"]

    # Version mismatch returns structured error
    mismatch = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id, "circuit_version": 1}))
    assert mismatch["error"] == "VERSION_CONFLICT"
    assert mismatch["current_version"] == 3

    # Correct version runs Qiskit and persists result
    ok = json.loads(t.invoke({"circuit_id": bell_circuit.circuit_id, "circuit_version": 3}))
    assert ok["circuit_version"] == 3
    assert ok["result"]["entanglement_info"]["is_entangled"] is True


def test_tools_handle_missing_circuit_and_invalid_qubit(db, bell_circuit):
    tools = _tool_map(db)
    missing = json.loads(tools["inspect_circuit"].invoke({"circuit_id": "does-not-exist"}))
    assert missing["error"] == "CIRCUIT_NOT_FOUND"

    bad_qubit = json.loads(
        tools["inspect_selected_qubit"].invoke({"circuit_id": bell_circuit.circuit_id, "qubit_id": "q9"})
    )
    assert bad_qubit["error"] == "QUBIT_NOT_FOUND"
