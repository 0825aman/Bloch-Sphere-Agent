"""
Integration tests for circuit mutation API endpoints (Phase 2).
Tests gate CRUD, qubit CRUD, undo, and validation through the HTTP layer.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.database import Base, get_db


TEST_DB_URL = "sqlite:///./data/test_mutations_api.db"
engine_test = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine_test)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine_test)
    app.dependency_overrides[get_db] = override_get_db
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Mutations Tester", "email": "mutations_api@example.com", "password": "Password1"},
    )
    assert reg.status_code == 201
    code = reg.json()["dev_verification_code"]
    ver = client.post("/api/v1/auth/verify-email", json={"email": "mutations_api@example.com", "code": code})
    assert ver.status_code == 200
    yield
    Base.metadata.drop_all(bind=engine_test)
    app.dependency_overrides.clear()


client = TestClient(app)


def _create_circuit(num_qubits: int = 2, name: str = "TestCircuit") -> dict:
    resp = client.post("/api/v1/circuit", json={"name": name, "num_qubits": num_qubits})
    assert resp.status_code == 201
    return resp.json()


# ── Gate endpoints ─────────────────────────────────────────────────────────────

class TestGateEndpoints:
    def test_add_h_gate(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        resp = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "H",
            "target_qubit_id": "q0",
            "step": 0,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert len(data["gates"]) == 1
        assert data["gates"][0]["type"] == "H"
        assert data["version"] == 2

    def test_add_cnot_with_control(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        # H on q0
        r1 = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "H", "target_qubit_id": "q0", "step": 0
        })
        assert r1.status_code == 201
        # CNOT: control=q0, target=q1
        r2 = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "CNOT",
            "target_qubit_id": "q1",
            "step": 1,
            "control_qubit_id": "q0",
            "circuit_version": r1.json()["version"],
        })
        assert r2.status_code == 201
        gates = r2.json()["gates"]
        cnot = next(g for g in gates if g["type"] == "CNOT")
        assert cnot["controls"] == ["q0"]
        assert cnot["targets"] == ["q1"]

    def test_add_gate_invalid_qubit_returns_422(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        resp = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "H",
            "target_qubit_id": "q99",
            "step": 0,
        })
        assert resp.status_code == 422

    def test_version_conflict_returns_409(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        resp = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "H",
            "target_qubit_id": "q0",
            "step": 0,
            "circuit_version": 999,  # wrong version
        })
        assert resp.status_code == 409

    def test_remove_gate(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        r1 = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "X", "target_qubit_id": "q0", "step": 0
        })
        gate_id = r1.json()["gates"][0]["id"]
        r2 = client.delete(f"/api/v1/circuit/{cid}/gates/{gate_id}")
        assert r2.status_code == 200
        assert len(r2.json()["gates"]) == 0

    def test_remove_nonexistent_gate_returns_422(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        resp = client.delete(f"/api/v1/circuit/{cid}/gates/nonexistent")
        assert resp.status_code == 422

    def test_replace_gate(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        r1 = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "X", "target_qubit_id": "q0", "step": 0
        })
        gate_id = r1.json()["gates"][0]["id"]
        r2 = client.put(f"/api/v1/circuit/{cid}/gates/{gate_id}", json={
            "new_gate_type": "Z",
            "circuit_version": r1.json()["version"],
        })
        assert r2.status_code == 200
        assert r2.json()["gates"][0]["type"] == "Z"

    def test_update_gate_params(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        r1 = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "RX",
            "target_qubit_id": "q0",
            "step": 0,
            "parameters": {"theta": 1.0},
        })
        gate_id = r1.json()["gates"][0]["id"]
        r2 = client.patch(f"/api/v1/circuit/{cid}/gates/{gate_id}/params", json={
            "parameters": {"theta": 2.5},
            "circuit_version": r1.json()["version"],
        })
        assert r2.status_code == 200
        assert abs(r2.json()["gates"][0]["parameters"]["theta"] - 2.5) < 0.001

    def test_move_gate(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        r1 = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "H", "target_qubit_id": "q0", "step": 0
        })
        gate_id = r1.json()["gates"][0]["id"]
        r2 = client.patch(f"/api/v1/circuit/{cid}/gates/{gate_id}/position", json={
            "new_step": 3,
            "new_target_qubit_id": "q0",
            "circuit_version": r1.json()["version"],
        })
        assert r2.status_code == 200
        assert r2.json()["gates"][0]["step"] == 3


# ── Qubit endpoints ───────────────────────────────────────────────────────────

class TestQubitEndpoints:
    def test_add_qubit(self):
        circuit = _create_circuit(num_qubits=1)
        cid = circuit["circuit_id"]
        resp = client.post(f"/api/v1/circuit/{cid}/qubits", json={})
        assert resp.status_code == 201
        assert resp.json()["num_qubits"] == 2

    def test_remove_free_qubit(self):
        circuit = _create_circuit(num_qubits=2)
        cid = circuit["circuit_id"]
        resp = client.delete(f"/api/v1/circuit/{cid}/qubits/q1")
        assert resp.status_code == 200
        assert resp.json()["num_qubits"] == 1

    def test_remove_qubit_in_use_returns_422(self):
        circuit = _create_circuit(num_qubits=2)
        cid = circuit["circuit_id"]
        client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "H", "target_qubit_id": "q0", "step": 0
        })
        resp = client.delete(f"/api/v1/circuit/{cid}/qubits/q0")
        assert resp.status_code == 422


# ── Undo ──────────────────────────────────────────────────────────────────────

class TestUndo:
    def test_undo_reverts_add_gate(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "H", "target_qubit_id": "q0", "step": 0
        })
        resp = client.post(f"/api/v1/circuit/{cid}/undo")
        assert resp.status_code == 200
        assert len(resp.json()["gates"]) == 0

    def test_undo_on_v1_circuit_returns_422(self):
        circuit = _create_circuit(name="FreshCircuit")
        cid = circuit["circuit_id"]
        resp = client.post(f"/api/v1/circuit/{cid}/undo")
        assert resp.status_code == 422


# ── Validation endpoint ───────────────────────────────────────────────────────

class TestValidationEndpoint:
    def test_valid_bell_state_has_no_errors(self):
        circuit = _create_circuit(num_qubits=2)
        cid = circuit["circuit_id"]
        r1 = client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "H", "target_qubit_id": "q0", "step": 0
        })
        client.post(f"/api/v1/circuit/{cid}/gates", json={
            "gate_type": "CNOT",
            "target_qubit_id": "q1",
            "step": 1,
            "control_qubit_id": "q0",
            "circuit_version": r1.json()["version"],
        })
        resp = client.post(f"/api/v1/circuit/{cid}/validate")
        assert resp.status_code == 200
        result = resp.json()
        assert result["is_valid"] is True
        assert result["errors"] == []

    def test_empty_circuit_is_valid(self):
        circuit = _create_circuit()
        cid = circuit["circuit_id"]
        resp = client.post(f"/api/v1/circuit/{cid}/validate")
        assert resp.status_code == 200
        assert resp.json()["is_valid"] is True

    def test_rename_circuit(self):
        circuit = _create_circuit(name="OldName")
        cid = circuit["circuit_id"]
        resp = client.patch(f"/api/v1/circuit/{cid}", json={"name": "NewName"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "NewName"
