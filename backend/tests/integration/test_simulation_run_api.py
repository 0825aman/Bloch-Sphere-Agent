"""
Integration tests for the simulation API endpoints (Milestone 3-J).

Tests:
  POST /api/v1/simulation/run
  GET  /api/v1/simulation/{circuit_id}/latest
  GET  /api/v1/simulation/{circuit_id}/status
  POST /api/v1/simulation/steps
  GET  /api/v1/simulation/steps/{run_id}
  POST /api/v1/simulation/measure
  GET  /api/v1/simulation/run/{run_id}
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.database import Base, get_db


# ── In-memory SQLite for tests (isolated from production DB) ─────────────────

TEST_DB_URL = "sqlite:///./data/test_sim_api.db"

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
        json={"full_name": "Sim Run Tester", "email": "simrun_api@example.com", "password": "Password1"},
    )
    assert reg.status_code == 201
    code = reg.json()["dev_verification_code"]
    ver = client.post("/api/v1/auth/verify-email", json={"email": "simrun_api@example.com", "code": code})
    assert ver.status_code == 200
    yield
    Base.metadata.drop_all(bind=engine_test)
    app.dependency_overrides.clear()


client = TestClient(app)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _create_bell_circuit() -> str:
    """Create a Bell state circuit and return its circuit_id."""
    res = client.post("/api/v1/circuit", json={"name": "Bell", "num_qubits": 2})
    assert res.status_code == 201, res.text
    circuit_id = res.json()["circuit_id"]

    # Add H gate on q0
    r = client.post(f"/api/v1/circuit/{circuit_id}/gates", json={
        "gate_type": "H", "target_qubit_id": "q0", "step": 0
    })
    assert r.status_code == 201, r.text

    # Add CNOT q0→q1
    r = client.post(f"/api/v1/circuit/{circuit_id}/gates", json={
        "gate_type": "CNOT", "target_qubit_id": "q1", "step": 1,
        "control_qubit_id": "q0"
    })
    assert r.status_code == 201, r.text

    return circuit_id


def _create_x_circuit() -> str:
    """Create a single-qubit X gate circuit and return circuit_id."""
    res = client.post("/api/v1/circuit", json={"name": "X gate", "num_qubits": 1})
    assert res.status_code == 201, res.text
    circuit_id = res.json()["circuit_id"]
    r = client.post(f"/api/v1/circuit/{circuit_id}/gates", json={
        "gate_type": "X", "target_qubit_id": "q0", "step": 0
    })
    assert r.status_code == 201, r.text
    return circuit_id


def _create_empty_circuit() -> str:
    """Create an empty 1-qubit circuit."""
    res = client.post("/api/v1/circuit", json={"name": "Empty", "num_qubits": 1})
    assert res.status_code == 201, res.text
    return res.json()["circuit_id"]


# ── Tests: POST /simulation/run ───────────────────────────────────────────────

class TestRunSimulation:
    def test_success_bell_state(self):
        cid = _create_bell_circuit()
        res = client.post("/api/v1/simulation/run", json={"circuit_id": cid})
        assert res.status_code == 200, res.text

        data = res.json()
        assert data["circuit_id"] == cid
        assert "run_id" in data
        assert "result" in data

        result = data["result"]
        assert result["num_qubits"] == 2
        assert len(result["statevector"]) == 4
        assert result["entanglement_info"]["is_entangled"] is True

    def test_circuit_not_found(self):
        res = client.post("/api/v1/simulation/run", json={"circuit_id": "nonexistent"})
        assert res.status_code == 404
        assert res.json()["detail"]["error"] == "CIRCUIT_NOT_FOUND"

    def test_version_conflict(self):
        cid = _create_x_circuit()
        res = client.post("/api/v1/simulation/run", json={
            "circuit_id": cid,
            "circuit_version": 9999,
        })
        assert res.status_code == 409
        assert res.json()["detail"]["error"] == "VERSION_CONFLICT"

    def test_persists_result_to_db(self):
        cid = _create_x_circuit()
        run_res = client.post("/api/v1/simulation/run", json={"circuit_id": cid})
        assert run_res.status_code == 200

        latest_res = client.get(f"/api/v1/simulation/{cid}/latest")
        assert latest_res.status_code == 200
        latest = latest_res.json()
        assert latest["circuit_id"] == cid
        assert latest["num_qubits"] == 1


# ── Tests: GET /simulation/{circuit_id}/latest ────────────────────────────────

class TestGetLatest:
    def test_no_result_returns_404(self):
        cid = _create_empty_circuit()
        res = client.get(f"/api/v1/simulation/{cid}/latest")
        assert res.status_code == 404
        assert res.json()["detail"]["error"] == "NO_SIMULATION"

    def test_circuit_not_found(self):
        res = client.get("/api/v1/simulation/nonexistent/latest")
        assert res.status_code == 404

    def test_returns_simulation_result_after_run(self):
        cid = _create_x_circuit()
        client.post("/api/v1/simulation/run", json={"circuit_id": cid})
        res = client.get(f"/api/v1/simulation/{cid}/latest")
        assert res.status_code == 200
        result = res.json()
        assert result["num_qubits"] == 1
        # X|0⟩ → prob(|1⟩) = 1
        amp_1 = next(a for a in result["statevector"] if a["basis"] == "|1⟩")
        assert abs(amp_1["probability"] - 1.0) < 1e-6


# ── Tests: GET /simulation/{circuit_id}/status ────────────────────────────────

class TestSimulationStatus:
    def test_status_after_run(self):
        cid = _create_x_circuit()
        client.post("/api/v1/simulation/run", json={"circuit_id": cid})

        res = client.get(f"/api/v1/simulation/{cid}/status")
        assert res.status_code == 200
        status = res.json()
        assert status["status"] == "completed"
        assert status["circuit_id"] == cid

    def test_no_run_returns_404(self):
        cid = _create_empty_circuit()
        res = client.get(f"/api/v1/simulation/{cid}/status")
        assert res.status_code == 404

    def test_circuit_not_found(self):
        res = client.get("/api/v1/simulation/nonexistent/status")
        assert res.status_code == 404


# ── Tests: POST /simulation/steps ─────────────────────────────────────────────

class TestStepSimulation:
    def test_bell_circuit_three_steps(self):
        cid = _create_bell_circuit()
        res = client.post("/api/v1/simulation/steps", json={"circuit_id": cid})
        assert res.status_code == 200, res.text

        data = res.json()
        assert data["circuit_id"] == cid
        assert "run_id" in data
        # Bell: initial + 2 unique gate steps = 3
        assert data["num_steps"] == 3
        assert len(data["steps"]) == 3

        # Initial step — not entangled
        assert data["steps"][0]["entanglement_info"]["is_entangled"] is False
        # After H on q0 — not yet entangled
        assert data["steps"][1]["entanglement_info"]["is_entangled"] is False
        # After CNOT — entangled
        assert data["steps"][2]["entanglement_info"]["is_entangled"] is True

    def test_get_step_results_by_run_id(self):
        cid = _create_bell_circuit()
        run_res = client.post("/api/v1/simulation/steps", json={"circuit_id": cid})
        run_id = run_res.json()["run_id"]

        get_res = client.get(f"/api/v1/simulation/steps/{run_id}")
        assert get_res.status_code == 200
        assert get_res.json()["num_steps"] == 3

    def test_get_single_step_initial(self):
        cid = _create_bell_circuit()
        run_res = client.post("/api/v1/simulation/steps", json={"circuit_id": cid})
        run_id = run_res.json()["run_id"]

        step_res = client.get(f"/api/v1/simulation/steps/{run_id}/0")
        assert step_res.status_code == 200
        assert step_res.json()["entanglement_info"]["is_entangled"] is False

    def test_get_single_step_final_entangled(self):
        cid = _create_bell_circuit()
        run_res = client.post("/api/v1/simulation/steps", json={"circuit_id": cid})
        run_id = run_res.json()["run_id"]

        step_res = client.get(f"/api/v1/simulation/steps/{run_id}/2")
        assert step_res.status_code == 200
        assert step_res.json()["entanglement_info"]["is_entangled"] is True

    def test_get_step_not_found(self):
        cid = _create_bell_circuit()
        run_res = client.post("/api/v1/simulation/steps", json={"circuit_id": cid})
        run_id = run_res.json()["run_id"]

        not_found = client.get(f"/api/v1/simulation/steps/{run_id}/999")
        assert not_found.status_code == 404

    def test_version_conflict(self):
        cid = _create_x_circuit()
        res = client.post("/api/v1/simulation/steps", json={
            "circuit_id": cid, "circuit_version": 9999
        })
        assert res.status_code == 409


# ── Tests: POST /simulation/measure ──────────────────────────────────────────

class TestMeasureCircuit:
    def test_x_gate_always_gives_1(self):
        cid = _create_x_circuit()
        res = client.post("/api/v1/simulation/measure", json={
            "circuit_id": cid, "shots": 100
        })
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["shots"] == 100
        assert data["counts"].get("1", 0) == 100

    def test_bell_only_00_and_11(self):
        cid = _create_bell_circuit()
        res = client.post("/api/v1/simulation/measure", json={
            "circuit_id": cid, "shots": 256
        })
        assert res.status_code == 200, res.text
        counts = res.json()["counts"]
        for key in counts:
            assert key in ("00", "11"), f"Unexpected outcome: {key!r}"

    def test_probabilities_sum_to_one(self):
        cid = _create_bell_circuit()
        res = client.post("/api/v1/simulation/measure", json={
            "circuit_id": cid, "shots": 256
        })
        assert res.status_code == 200
        probs = res.json()["probabilities"]
        assert abs(sum(probs.values()) - 1.0) < 1e-10

    def test_invalid_shots_zero(self):
        cid = _create_x_circuit()
        res = client.post("/api/v1/simulation/measure", json={
            "circuit_id": cid, "shots": 0
        })
        assert res.status_code == 422

    def test_circuit_not_found(self):
        res = client.post("/api/v1/simulation/measure", json={
            "circuit_id": "nonexistent", "shots": 100
        })
        assert res.status_code == 404


# ── Tests: GET /simulation/run/{run_id} ───────────────────────────────────────

class TestGetRunById:
    def test_success(self):
        cid = _create_x_circuit()
        run_res = client.post("/api/v1/simulation/run", json={"circuit_id": cid})
        run_id = run_res.json()["run_id"]

        get_res = client.get(f"/api/v1/simulation/run/{run_id}")
        assert get_res.status_code == 200
        assert get_res.json()["run_id"] == run_id
        assert get_res.json()["status"] == "completed"

    def test_not_found(self):
        res = client.get("/api/v1/simulation/run/nonexistent")
        assert res.status_code == 404
