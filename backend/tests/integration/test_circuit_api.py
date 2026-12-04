"""
Integration test: persistence — circuit survives backend restart.

Creates a circuit via the API, verifies it is stored in SQLite,
then re-queries it to simulate a backend restart scenario.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.database import Base, get_db


# ── In-memory SQLite for tests (isolated from production DB) ─────────────────
TEST_DB_URL = "sqlite:///./data/test_qubitlab.db"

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
        json={"full_name": "Circuit Tester", "email": "circuit_api@example.com", "password": "Password1"},
    )
    assert reg.status_code == 201
    code = reg.json()["dev_verification_code"]
    ver = client.post("/api/v1/auth/verify-email", json={"email": "circuit_api@example.com", "code": code})
    assert ver.status_code == 200
    yield
    Base.metadata.drop_all(bind=engine_test)
    app.dependency_overrides.clear()


client = TestClient(app)


class TestCircuitPersistence:
    def test_create_circuit_returns_201(self):
        resp = client.post("/api/v1/circuit", json={"name": "Test Bell State", "num_qubits": 2})
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Test Bell State"
        assert data["num_qubits"] == 2
        assert data["version"] == 1
        assert "circuit_id" in data

    def test_created_circuit_is_retrievable(self):
        # Create
        create_resp = client.post("/api/v1/circuit", json={"name": "Persistent Circuit", "num_qubits": 1})
        circuit_id = create_resp.json()["circuit_id"]

        # Retrieve (simulates what would happen after a backend restart
        # since the SQLite file persists independently of the process)
        get_resp = client.get(f"/api/v1/circuit/{circuit_id}")
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["circuit_id"] == circuit_id
        assert data["name"] == "Persistent Circuit"

    def test_circuit_not_found_returns_404(self):
        resp = client.get("/api/v1/circuit/nonexistent-id")
        assert resp.status_code == 404

    def test_circuit_has_correct_qubits(self):
        resp = client.post("/api/v1/circuit", json={"name": "2Q Circuit", "num_qubits": 2})
        circuit = resp.json()
        assert len(circuit["qubits"]) == 2
        assert circuit["qubits"][0]["id"] == "q0"
        assert circuit["qubits"][1]["id"] == "q1"

    def test_project_created_automatically(self):
        resp = client.post("/api/v1/circuit", json={"name": "No Project Circuit", "num_qubits": 1})
        circuit = resp.json()
        assert "project_id" in circuit
        assert circuit["project_id"] != ""


class TestSimulationEndpoint:
    def test_x_gate_on_zero_state(self):
        """X|0⟩ should give Bloch vector (0, 0, −1)."""
        resp = client.post("/api/v1/simulation/single-qubit", json={"gate_type": "X", "parameters": {}})
        assert resp.status_code == 200
        bv = resp.json()["bloch_vector"]
        assert abs(bv["z"] - (-1)) < 0.001

    def test_h_gate_on_zero_state(self):
        """H|0⟩ should give Bloch vector (1, 0, 0)."""
        resp = client.post("/api/v1/simulation/single-qubit", json={"gate_type": "H", "parameters": {}})
        assert resp.status_code == 200
        bv = resp.json()["bloch_vector"]
        assert abs(bv["x"] - 1) < 0.001

    def test_invalid_gate_returns_422(self):
        resp = client.post("/api/v1/simulation/single-qubit", json={"gate_type": "INVALID", "parameters": {}})
        assert resp.status_code == 422

    def test_all_13_gates_return_200(self):
        """Smoke test: all 13 gates from index 1.html must succeed."""
        gates = ["X", "Y", "Z", "H", "S", "Sdg", "T", "Tdg", "SX", "SXdg"]
        for gate in gates:
            resp = client.post("/api/v1/simulation/single-qubit", json={"gate_type": gate, "parameters": {}})
            assert resp.status_code == 200, f"Gate {gate} failed: {resp.text}"

        for gate, theta in [("RX", 1.5708), ("RY", 1.5708), ("RZ", 1.5708)]:
            resp = client.post(
                "/api/v1/simulation/single-qubit",
                json={"gate_type": gate, "parameters": {"theta": theta}},
            )
            assert resp.status_code == 200, f"Gate {gate} failed: {resp.text}"
