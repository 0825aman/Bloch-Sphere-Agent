"""Phase 6 integration tests: resource limits, timeout/concurrency bounds & full 13-step E2E lifecycle."""

from __future__ import annotations

import threading
import time
from unittest.mock import patch
import uuid

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
import pytest

from app.api.middleware.security import http_rate_limiter
from app.config import settings
from app.core.observability.metrics import metrics
from app.core.simulation.limits import SimulationResourceError, run_bounded_simulation
from app.main import app


class _ScriptedModel:
    def __init__(self, responses: list[AIMessage]) -> None:
        self._responses = list(responses)

    def bind_tools(self, _tools):
        return self

    def invoke(self, _messages):
        if self._responses:
            return self._responses.pop(0)
        return AIMessage(content="Done.")


def _auth_headers(client: TestClient, tag: str) -> dict[str, str]:
    email = f"p6_{tag}_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": f"User {tag}", "email": email, "password": "Password1"},
    )
    assert reg.status_code == 201
    code = reg.json()["dev_verification_code"]
    ver = client.post("/api/v1/auth/verify-email", json={"email": email, "code": code})
    assert ver.status_code == 200
    return {"X-Session-ID": ver.json()["session_id"]}


def test_circuit_and_simulation_resource_bounds(monkeypatch):
    http_rate_limiter.reset()
    with TestClient(app) as client:
        headers = _auth_headers(client, "limits")

        # Qubit cap on creation (422)
        monkeypatch.setattr(settings, "max_circuit_qubits", 3)
        res_too_wide = client.post(
            "/api/v1/circuit",
            json={"name": "Too Many Qubits", "num_qubits": 4},
            headers=headers,
        )
        assert res_too_wide.status_code == 422
        assert res_too_wide.json()["detail"]["error"] == "QUBIT_LIMIT_EXCEEDED"

        # Create 3-qubit circuit (max allowed), then reject 4th qubit via add_qubit
        ok = client.post(
            "/api/v1/circuit",
            json={"name": "Max Width", "num_qubits": 3},
            headers=headers,
        )
        assert ok.status_code == 201
        cid = ok.json()["circuit_id"]

        res_add_q = client.post(
            f"/api/v1/circuit/{cid}/qubits",
            json={"label": "q3"},
            headers=headers,
        )
        assert res_add_q.status_code == 422
        assert res_add_q.json()["detail"]["error"] == "QUBIT_LIMIT_EXCEEDED"

        # Gate cap on add_gate (422)
        monkeypatch.setattr(settings, "max_circuit_gates", 1)
        g1 = client.post(
            f"/api/v1/circuit/{cid}/gates",
            json={"gate_type": "H", "target_qubit_id": "q0", "step": 0},
            headers=headers,
        )
        assert g1.status_code == 201
        g2 = client.post(
            f"/api/v1/circuit/{cid}/gates",
            json={"gate_type": "X", "target_qubit_id": "q1", "step": 0},
            headers=headers,
        )
        assert g2.status_code == 422
        assert g2.json()["detail"]["error"] == "GATE_LIMIT_EXCEEDED"

        # Shot cap on measure (422)
        monkeypatch.setattr(settings, "max_simulation_shots", 100)
        meas_over = client.post(
            "/api/v1/simulation/measure",
            json={"circuit_id": cid, "shots": 101},
            headers=headers,
        )
        assert meas_over.status_code == 422
        assert meas_over.json()["detail"]["error"] == "SHOT_LIMIT_EXCEEDED"

        # Memory cap on simulation/run (422)
        monkeypatch.setattr(settings, "max_simulation_memory_mb", 0.00001)
        mem_over = client.post(
            "/api/v1/simulation/run",
            json={"circuit_id": cid},
            headers=headers,
        )
        assert mem_over.status_code == 422
        assert mem_over.json()["detail"]["error"] == "MEMORY_LIMIT_EXCEEDED"

        # Restore memory cap & test simulation timeout (504)
        monkeypatch.setattr(settings, "max_simulation_memory_mb", 64.0)
        monkeypatch.setattr(settings, "simulation_timeout_seconds", 0.05)
        with patch(
            "app.core.simulation.engine._run_statevector_simulation",
            side_effect=lambda *_args, **_kwargs: time.sleep(0.2),
        ):
            timed_out = client.post(
                "/api/v1/simulation/run",
                json={"circuit_id": cid},
                headers=headers,
            )
        assert timed_out.status_code == 504
        assert timed_out.json()["detail"]["error"] == "SIMULATION_TIMEOUT"


def test_simulation_concurrency_cap_returns_429(monkeypatch):
    monkeypatch.setattr(settings, "max_concurrent_simulations", 1)
    monkeypatch.setattr(settings, "simulation_timeout_seconds", 2.0)

    started = threading.Event()
    release = threading.Event()

    def _blocking_job() -> str:
        started.set()
        release.wait(timeout=1.5)
        return "ok"

    t = threading.Thread(target=lambda: run_bounded_simulation(_blocking_job))
    t.start()
    try:
        assert started.wait(timeout=1.0)
        with pytest.raises(SimulationResourceError) as exc_info:
            run_bounded_simulation(lambda: "second")
        assert exc_info.value.code == "CONCURRENCY_LIMIT_EXCEEDED"
        assert exc_info.value.http_status == 429
    finally:
        release.set()
        t.join(timeout=2.0)


def test_full_end_to_end_lifecycle_without_live_llm(monkeypatch):
    """
    Validate all 13 E2E steps cleanly:
    project -> circuit -> add gates -> simulate -> evidence -> agent explain
    -> agent write proposal -> approve -> verify v+1 -> agent activity
    -> compare versions -> restore -> export OpenQASM & Report -> AI-disabled circuit independence.
    """
    http_rate_limiter.reset()
    metrics.reset()

    with TestClient(app) as client:
        # 1. Authenticate user + project + 2-qubit circuit
        headers = _auth_headers(client, "e2e")

        proj = client.post(
            "/api/v1/projects",
            json={"name": "Phase 6 E2E Workspace"},
            headers=headers,
        )
        assert proj.status_code == 201
        project_id = proj.json()["project_id"]

        circ_res = client.post(
            "/api/v1/circuit",
            json={"name": "E2E Circuit", "num_qubits": 2, "project_id": project_id},
            headers=headers,
        )
        assert circ_res.status_code == 201
        cid = circ_res.json()["circuit_id"]

        # 2. Add initial H gate manually (v1 -> v2)
        g_h = client.post(
            f"/api/v1/circuit/{cid}/gates",
            json={"gate_type": "H", "target_qubit_id": "q0", "step": 0, "circuit_version": 1},
            headers=headers,
        )
        assert g_h.status_code == 201
        assert g_h.json()["version"] == 2

        # 3. Run simulation + verify evidence bundle
        sim = client.post("/api/v1/simulation/run", json={"circuit_id": cid}, headers=headers)
        assert sim.status_code == 200
        ev = client.get(f"/api/v1/simulation/{cid}/evidence", headers=headers)
        assert ev.status_code == 200
        assert ev.json()["has_statevector"] is True
        assert ev.json()["is_statevector_stale"] is False

        # 4. Agent read-only explain turn (scripted model, zero live network call)
        explain_model = _ScriptedModel([
            AIMessage(
                content="",
                tool_calls=[{"id": "i1", "name": "inspect_circuit", "args": {"circuit_id": cid}}],
                usage_metadata={"input_tokens": 20, "output_tokens": 10, "total_tokens": 30},
            ),
            AIMessage(
                content="Your circuit prepares |+> on q0 and |0> on q1.",
                usage_metadata={"input_tokens": 25, "output_tokens": 12, "total_tokens": 37},
            ),
        ])
        with patch("app.core.agent.providers.ProviderFactory.create_chat_model", return_value=explain_model):
            chat1 = client.post(
                "/api/v1/agent/chat",
                json={"circuit_id": cid, "message": "Explain my circuit"},
                headers=headers,
            )
        assert chat1.status_code == 200
        assert chat1.json()["pending_approvals"] == []

        # 5. Agent write proposal (add CNOT -> Bell state), staged NOT immediately applied
        propose_model = _ScriptedModel([
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "w1",
                        "name": "add_gate",
                        "args": {
                            "circuit_id": cid,
                            "gate_type": "CNOT",
                            "target_qubit_id": "q1",
                            "control_qubit_id": "q0",
                            "step": 1,
                        },
                    }
                ],
                usage_metadata={"input_tokens": 30, "output_tokens": 15, "total_tokens": 45},
            ),
            AIMessage(
                content="Staged a CNOT gate to entangle q0 and q1. Please approve.",
                usage_metadata={"input_tokens": 20, "output_tokens": 10, "total_tokens": 30},
            ),
        ])
        with patch("app.core.agent.providers.ProviderFactory.create_chat_model", return_value=propose_model):
            chat2 = client.post(
                "/api/v1/agent/chat",
                json={"circuit_id": cid, "message": "Entangle q0 and q1"},
                headers=headers,
            )
        assert chat2.status_code == 200
        assert len(chat2.json()["pending_approvals"]) == 1
        approval_id = chat2.json()["pending_approvals"][0]["approval_id"]
        assert client.get(f"/api/v1/circuit/{cid}", headers=headers).json()["version"] == 2

        # 6. Human approval -> applies mutation to v3 and auto-simulates Bell state
        approved = client.post(
            f"/api/v1/agent/approvals/{approval_id}/approve",
            json={"reason": "Approved for Bell pair"},
            headers=headers,
        )
        assert approved.status_code == 200
        assert approved.json()["circuit"]["version"] == 3
        assert approved.json()["simulation"]["entanglement_info"]["is_entangled"] is True

        # 7. Activity timeline + version compare + non-destructive restore (v3 -> v4 restoring v2)
        act = client.get(f"/api/v1/agent/activity/{cid}", headers=headers)
        assert act.status_code == 200
        assert len(act.json()["items"]) >= 4

        cmp_res = client.get(
            f"/api/v1/circuit/{cid}/compare?from_version=2&to_version=3",
            headers=headers,
        )
        assert cmp_res.status_code == 200
        assert len(cmp_res.json()["added_gates"]) == 1

        rest = client.post(
            f"/api/v1/circuit/{cid}/restore/2?circuit_version=3",
            headers=headers,
        )
        assert rest.status_code == 200
        assert rest.json()["version"] == 4
        assert len(rest.json()["gates"]) == 1

        # 8. Export OpenQASM & Markdown Report
        qasm = client.get(f"/api/v1/export/{cid}/circuit?format=openqasm2", headers=headers)
        assert qasm.status_code == 200
        assert "OPENQASM 2.0;" in qasm.json()["content"]

        report = client.get(f"/api/v1/export/{cid}/report?format=markdown", headers=headers)
        assert report.status_code == 200
        assert "# QubitLab Execution Report" in report.json()["content"]

        # 9. Verify AI unavailability leaves circuit editor & Qiskit simulator 100% functional
        monkeypatch.setattr(settings, "agent_enabled", False)
        offline_sim = client.post("/api/v1/simulation/run", json={"circuit_id": cid}, headers=headers)
        assert offline_sim.status_code == 200

        # 10. Metrics endpoint reflects simulations & agent turns
        snap = client.get("/api/v1/metrics", headers=headers).json()
        assert snap["simulation"]["runs_total"] >= 3
        assert snap["agent"]["turns_total"] >= 2
