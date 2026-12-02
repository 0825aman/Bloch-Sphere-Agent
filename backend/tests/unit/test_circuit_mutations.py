"""
Unit tests for CircuitMutationService.
Tests the service layer in isolation using an in-memory SQLite test DB.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base
from app.db import repositories as repo
from app.core.circuit.models import Circuit, GateParameter, GateType, InitialState
from app.core.circuit.mutations import CircuitMutationService


# ── Test DB setup ─────────────────────────────────────────────────────────────

TEST_DB_URL = "sqlite:///./data/test_mutations.db"
engine_test = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine_test)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine_test)
    yield
    Base.metadata.drop_all(bind=engine_test)


@pytest.fixture
def db():
    session = TestSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def persisted_circuit(db):
    """Create a 2-qubit circuit persisted to the test DB."""
    project = repo.create_project(db, "TestProject")
    circuit = Circuit.empty(project_id=project.project_id, name="TestCircuit", num_qubits=2)
    model = repo.create_circuit(db, project.project_id, circuit.name, circuit.model_dump(mode="json"))
    circuit.circuit_id = model.circuit_id
    repo.update_circuit(db, model.circuit_id, circuit.model_dump(mode="json"), 1)
    return circuit


# ── add_gate ──────────────────────────────────────────────────────────────────

class TestAddGate:
    def test_add_h_gate_succeeds(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        updated, validation = svc.add_gate(persisted_circuit, GateType.H, "q0", step=0)
        assert validation.is_valid is True
        assert len(updated.gates) == 1
        assert updated.gates[0].type == GateType.H
        assert updated.version == 2

    def test_version_increments(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        updated, _ = svc.add_gate(persisted_circuit, GateType.X, "q0", step=0)
        assert updated.version == persisted_circuit.version + 1

    def test_add_cnot_with_control(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        # First add H to q0
        c1, _ = svc.add_gate(persisted_circuit, GateType.H, "q0", step=0)
        # Then CNOT: control=q0, target=q1
        c2, validation = svc.add_gate(c1, GateType.CNOT, "q1", step=1, control_qubit_id="q0")
        assert validation.is_valid is True
        cnot = next(g for g in c2.gates if g.type == GateType.CNOT)
        assert cnot.controls == ["q0"]
        assert cnot.targets == ["q1"]

    def test_add_gate_invalid_qubit_returns_error(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        updated, validation = svc.add_gate(persisted_circuit, GateType.H, "q99", step=0)
        assert validation.is_valid is False
        assert updated is persisted_circuit  # original unchanged

    def test_add_rx_gate_with_theta(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        updated, validation = svc.add_gate(
            persisted_circuit, GateType.RX, "q0", step=0,
            parameters=GateParameter(theta=1.5708),
        )
        assert validation.is_valid is True
        assert updated.gates[0].parameters.theta == pytest.approx(1.5708, abs=0.001)

    def test_mutation_history_saved(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        svc.add_gate(persisted_circuit, GateType.H, "q0", step=0)
        history = repo.get_circuit_history(db, persisted_circuit.circuit_id)
        assert len(history) >= 1
        assert history[0].action == "ADD_GATE"


# ── remove_gate ───────────────────────────────────────────────────────────────

class TestRemoveGate:
    def test_remove_existing_gate(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        c1, _ = svc.add_gate(persisted_circuit, GateType.H, "q0", step=0)
        gate_id = c1.gates[0].id
        c2, validation = svc.remove_gate(c1, gate_id)
        assert validation.is_valid is True
        assert len(c2.gates) == 0

    def test_remove_nonexistent_gate_returns_error(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        _, validation = svc.remove_gate(persisted_circuit, "nonexistent-gate-id")
        assert validation.is_valid is False
        assert any(e.code == "GATE_NOT_FOUND" for e in validation.errors)


# ── move_gate ─────────────────────────────────────────────────────────────────

class TestMoveGate:
    def test_move_gate_to_new_step(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        c1, _ = svc.add_gate(persisted_circuit, GateType.H, "q0", step=0)
        gate_id = c1.gates[0].id
        c2, validation = svc.move_gate(c1, gate_id, new_step=3, new_target_qubit_id="q0")
        assert validation.is_valid is True
        assert c2.gates[0].step == 3

    def test_move_gate_to_different_qubit(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        c1, _ = svc.add_gate(persisted_circuit, GateType.H, "q0", step=0)
        gate_id = c1.gates[0].id
        c2, validation = svc.move_gate(c1, gate_id, new_step=0, new_target_qubit_id="q1")
        assert validation.is_valid is True
        assert c2.gates[0].targets == ["q1"]


# ── replace_gate ──────────────────────────────────────────────────────────────

class TestReplaceGate:
    def test_replace_x_with_z(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        c1, _ = svc.add_gate(persisted_circuit, GateType.X, "q0", step=0)
        gate_id = c1.gates[0].id
        c2, validation = svc.replace_gate(c1, gate_id, GateType.Z)
        assert validation.is_valid is True
        assert c2.gates[0].type == GateType.Z

    def test_replace_clears_params_for_non_rotation(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        c1, _ = svc.add_gate(
            persisted_circuit, GateType.RX, "q0", step=0,
            parameters=GateParameter(theta=1.5)
        )
        gate_id = c1.gates[0].id
        c2, _ = svc.replace_gate(c1, gate_id, GateType.H)
        assert c2.gates[0].parameters.theta is None


# ── update_gate_parameters ────────────────────────────────────────────────────

class TestUpdateGateParams:
    def test_update_theta(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        c1, _ = svc.add_gate(
            persisted_circuit, GateType.RX, "q0", step=0,
            parameters=GateParameter(theta=1.0),
        )
        gate_id = c1.gates[0].id
        c2, validation = svc.update_gate_parameters(c1, gate_id, GateParameter(theta=2.5))
        assert validation.is_valid is True
        assert c2.gates[0].parameters.theta == pytest.approx(2.5)


# ── add_qubit / remove_qubit ──────────────────────────────────────────────────

class TestQubitMutations:
    def test_add_qubit_increases_count(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        updated, _ = svc.add_qubit(persisted_circuit)
        assert updated.num_qubits == 3
        assert len(updated.qubits) == 3

    def test_add_qubit_with_label(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        updated, _ = svc.add_qubit(persisted_circuit, label="ancilla")
        assert updated.qubits[-1].label == "ancilla"

    def test_remove_free_qubit(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        # q1 has no gates
        updated, validation = svc.remove_qubit(persisted_circuit, "q1")
        assert validation.is_valid is True
        assert updated.num_qubits == 1

    def test_remove_qubit_with_gates_fails(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        c1, _ = svc.add_gate(persisted_circuit, GateType.H, "q0", step=0)
        _, validation = svc.remove_qubit(c1, "q0")
        assert validation.is_valid is False
        assert any(e.code == "QUBIT_IN_USE" for e in validation.errors)


# ── undo ──────────────────────────────────────────────────────────────────────

class TestUndo:
    def test_undo_reverts_last_add_gate(self, db, persisted_circuit):
        svc = CircuitMutationService(db)
        c1, _ = svc.add_gate(persisted_circuit, GateType.H, "q0", step=0)
        assert len(c1.gates) == 1
        reverted = svc.undo(persisted_circuit.circuit_id)
        assert reverted is not None
        assert len(reverted.gates) == 0

    def test_undo_on_initial_circuit_returns_none(self, db):
        db2 = db
        project = repo.create_project(db2, "UndoTest")
        circuit = Circuit.empty(project_id=project.project_id, name="UndoCircuit", num_qubits=1)
        model = repo.create_circuit(db2, project.project_id, circuit.name, circuit.model_dump(mode="json"))
        circuit.circuit_id = model.circuit_id
        repo.update_circuit(db2, model.circuit_id, circuit.model_dump(mode="json"), 1)
        svc = CircuitMutationService(db2)
        result = svc.undo(circuit.circuit_id)
        assert result is None
