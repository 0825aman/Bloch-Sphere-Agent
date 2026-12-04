"""Integration tests for Phase 5 circuit versions, semantic compare, restore, ownership & exports."""

from __future__ import annotations

import json
import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _auth_headers(tag: str) -> dict[str, str]:
    tc = TestClient(app)
    email = f"p5ce_{tag}_{uuid.uuid4().hex[:8]}@example.com"
    reg = tc.post(
        "/api/v1/auth/register",
        json={"full_name": f"User {tag}", "email": email, "password": "Password1"},
    )
    assert reg.status_code == 201
    code = reg.json()["dev_verification_code"]
    ver = tc.post("/api/v1/auth/verify-email", json={"email": email, "code": code})
    assert ver.status_code == 200
    return {"X-Session-ID": ver.json()["session_id"]}


def test_version_pagination_semantic_compare_and_non_destructive_restore():
    headers = _auth_headers("restore")
    create_res = client.post(
        "/api/v1/circuit",
        json={"name": "Restore Flow", "num_qubits": 2},
        headers=headers,
    )
    assert create_res.status_code == 201
    cid = create_res.json()["circuit_id"]

    # v1 -> v2: Add H on q0
    r2 = client.post(
        f"/api/v1/circuit/{cid}/gates",
        json={"gate_type": "H", "target_qubit_id": "q0", "step": 0, "circuit_version": 1},
        headers=headers,
    )
    assert r2.status_code == 201
    assert r2.json()["version"] == 2
    h_gate_id = r2.json()["gates"][0]["id"]

    # v2 -> v3: Add CNOT on q1 controlled by q0
    r3 = client.post(
        f"/api/v1/circuit/{cid}/gates",
        json={
            "gate_type": "CNOT",
            "target_qubit_id": "q1",
            "control_qubit_id": "q0",
            "step": 1,
            "circuit_version": 2,
        },
        headers=headers,
    )
    assert r3.status_code == 201
    assert r3.json()["version"] == 3

    # v3 -> v4: Remove H gate
    r4 = client.delete(
        f"/api/v1/circuit/{cid}/gates/{h_gate_id}?circuit_version=3",
        headers=headers,
    )
    assert r4.status_code == 200
    assert r4.json()["version"] == 4

    # Paginated version list
    vers_res = client.get(f"/api/v1/circuit/{cid}/versions?limit=2&offset=0", headers=headers)
    assert vers_res.status_code == 200
    vdata = vers_res.json()
    assert vdata["total"] == 3
    assert len(vdata["items"]) == 2
    assert vdata["available_versions"] == [1, 2, 3, 4]

    # Compare v2 vs v4
    cmp_res = client.get(
        f"/api/v1/circuit/{cid}/compare?from_version=2&to_version=4",
        headers=headers,
    )
    assert cmp_res.status_code == 200
    diff = cmp_res.json()
    assert len(diff["added_gates"]) == 1  # CNOT
    assert len(diff["removed_gates"]) == 1  # H

    # Non-destructive restore of v3 -> creates v5!
    rest_res = client.post(
        f"/api/v1/circuit/{cid}/restore/3?circuit_version=4",
        headers=headers,
    )
    assert rest_res.status_code == 200
    restored = rest_res.json()
    assert restored["version"] == 5
    assert len(restored["gates"]) == 2

    # History preserves all prior mutations plus RESTORE_VERSION
    hist_res = client.get(f"/api/v1/circuit/{cid}/history", headers=headers)
    assert hist_res.status_code == 200
    actions = [item["action"] for item in hist_res.json()]
    assert "RESTORE_VERSION" in actions
    assert len(actions) == 4


def test_ownership_isolation_and_exports_without_llm():
    owner_h = _auth_headers("owner")
    other_h = _auth_headers("intruder")

    res = client.post(
        "/api/v1/circuit",
        json={"name": "Private Bell", "num_qubits": 2},
        headers=owner_h,
    )
    assert res.status_code == 201
    cid = res.json()["circuit_id"]

    # Other authenticated user gets 403 and unauthenticated caller gets 401
    assert client.get(f"/api/v1/circuit/{cid}", headers=other_h).status_code == 403
    assert client.get(f"/api/v1/circuit/{cid}").status_code == 401
    assert client.get(f"/api/v1/export/{cid}/circuit?format=openqasm2", headers=other_h).status_code == 403

    # Owner adds H + CNOT, simulates, and exports QASM2, QASM3, CSV, Report
    client.post(
        f"/api/v1/circuit/{cid}/gates",
        json={"gate_type": "H", "target_qubit_id": "q0", "step": 0},
        headers=owner_h,
    )
    client.post(
        f"/api/v1/circuit/{cid}/gates",
        json={"gate_type": "CNOT", "target_qubit_id": "q1", "control_qubit_id": "q0", "step": 1},
        headers=owner_h,
    )
    sim_res = client.post("/api/v1/simulation/run", json={"circuit_id": cid}, headers=owner_h)
    assert sim_res.status_code == 200

    q2 = client.get(f"/api/v1/export/{cid}/circuit?format=openqasm2", headers=owner_h)
    assert q2.status_code == 200
    assert "OPENQASM 2.0;" in q2.json()["content"]

    q3 = client.get(f"/api/v1/export/{cid}/circuit?format=openqasm3", headers=owner_h)
    assert q3.status_code == 200
    assert "OPENQASM 3.0;" in q3.json()["content"]

    sim_csv = client.get(f"/api/v1/export/{cid}/simulation?format=csv", headers=owner_h)
    assert sim_csv.status_code == 200
    assert "basis_amplitude" in sim_csv.json()["content"]

    rep_md = client.get(f"/api/v1/export/{cid}/report?format=markdown", headers=owner_h)
    assert rep_md.status_code == 200
    assert "# QubitLab Execution Report" in rep_md.json()["content"]

    # Settings session cookie bootstrap works
    sess = client.post("/api/v1/settings/session")
    assert sess.status_code == 200
    assert sess.json()["session_id"].startswith("sess_")
    assert json.loads(client.get(f"/api/v1/export/{cid}/circuit?format=json", headers=owner_h).json()["content"])["circuit"]["circuit_id"] == cid
