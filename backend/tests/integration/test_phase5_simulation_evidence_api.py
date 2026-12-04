"""Integration tests for Phase 5 simulation evidence, density matrices, staleness & WebSockets."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
import pytest
from starlette.websockets import WebSocketDisconnect

from app.main import app

client = TestClient(app)


def _auth_headers(tag: str) -> dict[str, str]:
    tc = TestClient(app)
    email = f"p5sim_{tag}_{uuid.uuid4().hex[:8]}@example.com"
    reg = tc.post(
        "/api/v1/auth/register",
        json={"full_name": f"User {tag}", "email": email, "password": "Password1"},
    )
    assert reg.status_code == 201
    code = reg.json()["dev_verification_code"]
    ver = tc.post("/api/v1/auth/verify-email", json={"email": email, "code": code})
    assert ver.status_code == 200
    return {"X-Session-ID": ver.json()["session_id"]}


def test_simulation_evidence_density_matrices_measurement_persistence_and_staleness():
    headers = _auth_headers("ev")
    c_res = client.post(
        "/api/v1/circuit",
        json={"name": "Bell Evidence", "num_qubits": 2},
        headers=headers,
    )
    assert c_res.status_code == 201
    cid = c_res.json()["circuit_id"]

    client.post(
        f"/api/v1/circuit/{cid}/gates",
        json={"gate_type": "H", "target_qubit_id": "q0", "step": 0},
        headers=headers,
    )
    client.post(
        f"/api/v1/circuit/{cid}/gates",
        json={"gate_type": "CNOT", "target_qubit_id": "q1", "control_qubit_id": "q0", "step": 1},
        headers=headers,
    )

    sim_res = client.post("/api/v1/simulation/run", json={"circuit_id": cid}, headers=headers)
    assert sim_res.status_code == 200
    sim_body = sim_res.json()["result"]
    assert sim_body["provenance"] == "exact_statevector"
    assert sim_body["simulator_backend"] == "qiskit_statevector"
    assert sim_body["execution_time_ms"] >= 0.0
    # 2 qubits -> 4x4 full density matrix + 2x2 reduced matrices
    assert sim_body["density_matrix"] is not None
    assert len(sim_body["density_matrix"]) == 4
    assert len(sim_body["per_qubit"][0]["density_matrix"]) == 2
    assert abs(sim_body["per_qubit"][0]["density_matrix"][0][0]["re"] - 0.5) < 1e-4

    meas_res = client.post(
        "/api/v1/simulation/measure",
        json={"circuit_id": cid, "shots": 256},
        headers=headers,
    )
    assert meas_res.status_code == 200
    assert meas_res.json()["provenance"] == "sampled_measurement"
    assert sum(meas_res.json()["counts"].values()) == 256

    ev_res = client.get(f"/api/v1/simulation/{cid}/evidence", headers=headers)
    assert ev_res.status_code == 200
    ev = ev_res.json()
    assert ev["has_statevector"] is True
    assert ev["has_measurement"] is True
    assert ev["is_statevector_stale"] is False
    assert ev["is_measurement_stale"] is False
    assert ev["provenance_summary"]["statevector"] == "exact_statevector"
    assert ev["provenance_summary"]["measurement"] == "sampled_measurement"
    assert ev["provenance_summary"]["density_matrix"] == "exact_density_matrix"

    # Mutate circuit -> both /latest and /evidence accurately reflect stale simulation
    client.post(
        f"/api/v1/circuit/{cid}/gates",
        json={"gate_type": "X", "target_qubit_id": "q0", "step": 2},
        headers=headers,
    )
    latest_after = client.get(f"/api/v1/simulation/{cid}/latest", headers=headers)
    assert latest_after.status_code == 200
    assert latest_after.json()["is_stale"] is True

    ev_stale = client.get(f"/api/v1/simulation/{cid}/evidence", headers=headers).json()
    assert ev_stale["is_statevector_stale"] is True
    assert ev_stale["is_measurement_stale"] is True


def test_websocket_broadcasts_and_ownership_rejection():
    owner_h = _auth_headers("ws")
    owner_sid = owner_h["X-Session-ID"]
    c_res = client.post(
        "/api/v1/circuit",
        json={"name": "WS Test", "num_qubits": 1},
        headers=owner_h,
    )
    cid = c_res.json()["circuit_id"]

    # Unauthorized WS session closes cleanly with 1008
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/api/v1/simulation/ws/{cid}?session_id=wrong-user"):
            pass
    assert exc_info.value.code == 1008

    # Owner WS receives circuit_updated, simulation_started, simulation_completed, measurement_result
    with client.websocket_connect(f"/api/v1/simulation/ws/{cid}?session_id={owner_sid}") as ws:
        client.post(
            f"/api/v1/circuit/{cid}/gates",
            json={"gate_type": "H", "target_qubit_id": "q0", "step": 0},
            headers=owner_h,
        )
        msg1 = ws.receive_json()
        assert msg1["type"] == "circuit_updated"

        client.post("/api/v1/simulation/run", json={"circuit_id": cid}, headers=owner_h)
        msg2 = ws.receive_json()
        msg3 = ws.receive_json()
        assert msg2["type"] == "simulation_started"
        assert msg3["type"] == "simulation_completed"
        assert msg3["payload"]["provenance"] == "exact_statevector"

        client.post("/api/v1/simulation/measure", json={"circuit_id": cid, "shots": 64}, headers=owner_h)
        msg4 = ws.receive_json()
        assert msg4["type"] == "measurement_result"
        assert sum(msg4["payload"]["counts"].values()) == 64
