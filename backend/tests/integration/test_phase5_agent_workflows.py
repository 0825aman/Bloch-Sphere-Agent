"""End-to-end integration tests for Phase 5 Agent Workflows A-E, Approval Safety & Traceability."""

from __future__ import annotations

from unittest.mock import patch
import uuid

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
import pytest
from starlette.websockets import WebSocketDisconnect

from app.core.agent.gateway import GatewayUnavailableError
from app.main import app

client = TestClient(app)


def _auth_headers(tag: str) -> dict[str, str]:
    tc = TestClient(app)
    email = f"p5wf_{tag}_{uuid.uuid4().hex[:8]}@example.com"
    reg = tc.post(
        "/api/v1/auth/register",
        json={"full_name": f"User {tag}", "email": email, "password": "Password1"},
    )
    assert reg.status_code == 201
    code = reg.json()["dev_verification_code"]
    ver = tc.post("/api/v1/auth/verify-email", json={"email": email, "code": code})
    assert ver.status_code == 200
    return {"X-Session-ID": ver.json()["session_id"]}


class _ScriptedFakeModel:
    """Mock LLM returning predetermined AIMessage tool calls and final replies."""

    def __init__(self, responses: list[AIMessage]) -> None:
        self._responses = list(responses)

    def bind_tools(self, _tools):
        return self

    def invoke(self, _messages):
        if self._responses:
            return self._responses.pop(0)
        return AIMessage(content="Done.")


def test_workflow_a_readonly_strips_think_tags_and_creates_no_approval():
    headers = _auth_headers("wfa")
    cid = client.post(
        "/api/v1/circuit",
        json={"name": "Workflow A", "num_qubits": 1},
        headers=headers,
    ).json()["circuit_id"]

    scripted = _ScriptedFakeModel([
        AIMessage(
            content="<think>secret chain of thought</think>",
            tool_calls=[
                {"id": "tc1", "name": "inspect_circuit", "args": {"circuit_id": cid}}
            ],
            usage_metadata={"input_tokens": 30, "output_tokens": 15, "total_tokens": 45},
        ),
        AIMessage(
            content="<think>more private thoughts</think>Your circuit currently has 1 qubit and 0 gates.",
            usage_metadata={"input_tokens": 40, "output_tokens": 20, "total_tokens": 60},
        ),
    ])

    with patch("app.core.agent.providers.ProviderFactory.create_chat_model", return_value=scripted):
        res = client.post(
            "/api/v1/agent/chat",
            json={"circuit_id": cid, "message": "What is in my circuit?"},
            headers=headers,
        )

    assert res.status_code == 200
    data = res.json()
    assert data["pending_approvals"] == []
    assert "secret chain of thought" not in data["response"]
    assert "more private thoughts" not in data["response"]
    assert "1 qubit and 0 gates" in data["response"]
    assert data["execution_id"] is not None
    assert len(data["activity_events"]) >= 4

    # Circuit version remained v1
    circ = client.get(f"/api/v1/circuit/{cid}", headers=headers).json()
    assert circ["version"] == 1

    # Execution detail trace excludes private reasoning tags
    exec_detail = client.get(
        f"/api/v1/agent/executions/detail/{data['execution_id']}",
        headers=headers,
    )
    assert exec_detail.status_code == 200
    raw_trace = exec_detail.text
    assert "secret chain of thought" not in raw_trace
    assert "Executed workflow nodes" in exec_detail.json()["reasoning_summary"]


def test_workflow_b_write_proposal_approval_replay_prevention_and_ws_sync():
    headers = _auth_headers("wfb")
    sid = headers["X-Session-ID"]
    other_headers = _auth_headers("wfb-intruder")
    cid = client.post(
        "/api/v1/circuit",
        json={"name": "Bell Build", "num_qubits": 2},
        headers=headers,
    ).json()["circuit_id"]

    # Stage a multi-step Bell circuit (H on q0 + CNOT q0->q1)
    scripted = _ScriptedFakeModel([
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "w1",
                    "name": "add_gate",
                    "args": {
                        "circuit_id": cid,
                        "gate_type": "H",
                        "target_qubit_id": "q0",
                        "step": 0,
                    },
                },
                {
                    "id": "w2",
                    "name": "add_gate",
                    "args": {
                        "circuit_id": cid,
                        "gate_type": "CNOT",
                        "target_qubit_id": "q1",
                        "control_qubit_id": "q0",
                        "step": 1,
                    },
                },
            ],
            usage_metadata={"input_tokens": 60, "output_tokens": 30, "total_tokens": 90},
        ),
        AIMessage(
            content="I staged a Bell state creation (H on q0, CNOT q0->q1). Please approve to apply.",
            usage_metadata={"input_tokens": 35, "output_tokens": 15, "total_tokens": 50},
        ),
    ])

    with patch("app.core.agent.providers.ProviderFactory.create_chat_model", return_value=scripted):
        chat_res = client.post(
            "/api/v1/agent/chat",
            json={"circuit_id": cid, "message": "Create a Bell state on q0 and q1"},
            headers=headers,
        )

    assert chat_res.status_code == 200
    body = chat_res.json()
    assert len(body["pending_approvals"]) == 1
    approval = body["pending_approvals"][0]
    approval_id = approval["approval_id"]
    assert approval["operation_type"] == "multi_step_mutation"
    assert approval["base_version"] == 1
    assert len(approval["diff"]["added_gates"]) == 2
    assert len(approval["consequences"]) == 2

    # BEFORE approval: live circuit MUST still be untouched at v1 with 0 gates!
    pre_circ = client.get(f"/api/v1/circuit/{cid}", headers=headers).json()
    assert pre_circ["version"] == 1
    assert len(pre_circ["gates"]) == 0

    # Other session CANNOT approve (403)
    assert (
        client.post(f"/api/v1/agent/approvals/{approval_id}/approve", headers=other_headers).status_code
        == 403
    )

    # Connect WebSocket to verify live sync on approval
    with client.websocket_connect(f"/api/v1/agent/ws/{cid}?session_id={sid}") as ws:
        snap = ws.receive_json()
        assert snap["type"] == "agent_snapshot"
        assert len(snap["pending_approvals"]) == 1

        app_res = client.post(
            f"/api/v1/agent/approvals/{approval_id}/approve",
            json={"reason": "Looks good"},
            headers=headers,
        )
        assert app_res.status_code == 200
        app_data = app_res.json()
        assert app_data["circuit"]["version"] == 2
        assert len(app_data["circuit"]["gates"]) == 2
        assert app_data["simulation"]["entanglement_info"]["is_entangled"] is True
        probs = {s["basis"]: s["probability"] for s in app_data["simulation"]["statevector"]}
        assert abs(probs["|00⟩"] - 0.5) < 1e-4
        assert abs(probs["|11⟩"] - 0.5) < 1e-4

        # Verify WS received activity, approval_resolved, circuit_updated, simulation_completed
        received_types = set()
        for _ in range(5):
            ev = ws.receive_json()
            received_types.add(ev["type"])
        assert {"agent_activity", "approval_resolved", "circuit_updated", "simulation_completed"}.issubset(
            received_types
        )

    # Duplicate approval replay MUST be rejected with 409 Conflict
    replay = client.post(f"/api/v1/agent/approvals/{approval_id}/approve", headers=headers)
    assert replay.status_code == 409

    # History shows agent actor attribution
    hist = client.get(f"/api/v1/circuit/{cid}/history", headers=headers).json()
    assert hist[0]["actor"] == "agent"


def test_workflow_c_rejection_and_workflow_d_stale_conflict():
    headers = _auth_headers("wfcd")
    cid = client.post(
        "/api/v1/circuit",
        json={"name": "Reject & Stale", "num_qubits": 2},
        headers=headers,
    ).json()["circuit_id"]

    # Scenario C: Stage H gate then REJECT it
    scripted_reject = _ScriptedFakeModel([
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "rj1",
                    "name": "add_gate",
                    "args": {"circuit_id": cid, "gate_type": "X", "target_qubit_id": "q0", "step": 0},
                }
            ],
        ),
        AIMessage(content="Staged X gate on q0."),
    ])
    with patch("app.core.agent.providers.ProviderFactory.create_chat_model", return_value=scripted_reject):
        res1 = client.post(
            "/api/v1/agent/chat",
            json={"circuit_id": cid, "message": "Add X to q0"},
            headers=headers,
        )
    assert res1.status_code == 200
    app_rej_id = res1.json()["pending_approvals"][0]["approval_id"]

    rej_res = client.post(
        f"/api/v1/agent/approvals/{app_rej_id}/reject",
        json={"reason": "Not needed"},
        headers=headers,
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["approval"]["status"] == "rejected"
    assert client.get(f"/api/v1/circuit/{cid}", headers=headers).json()["version"] == 1
    assert len(client.get(f"/api/v1/circuit/{cid}", headers=headers).json()["gates"]) == 0

    # Scenario D: Stage H gate at v1, mutate manually to v2, then try to approve -> 409 STALE_APPROVAL
    scripted_stale = _ScriptedFakeModel([
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "st1",
                    "name": "add_gate",
                    "args": {"circuit_id": cid, "gate_type": "H", "target_qubit_id": "q0", "step": 0},
                }
            ],
        ),
        AIMessage(content="Staged H gate on q0."),
    ])
    with patch("app.core.agent.providers.ProviderFactory.create_chat_model", return_value=scripted_stale):
        res2 = client.post(
            "/api/v1/agent/chat",
            json={"circuit_id": cid, "message": "Add H to q0"},
            headers=headers,
        )
    assert res2.status_code == 200
    stale_app_id = res2.json()["pending_approvals"][0]["approval_id"]

    # Manual mutation moves circuit v1 -> v2
    man = client.post(
        f"/api/v1/circuit/{cid}/gates",
        json={"gate_type": "Z", "target_qubit_id": "q1", "step": 0, "circuit_version": 1},
        headers=headers,
    )
    assert man.status_code == 201
    assert man.json()["version"] == 2

    # Attempt to approve stale proposal MUST return 409 Conflict and NOT mutate v2 circuit
    stale_try = client.post(f"/api/v1/agent/approvals/{stale_app_id}/approve", headers=headers)
    assert stale_try.status_code == 409
    assert client.get(f"/api/v1/circuit/{cid}", headers=headers).json()["version"] == 2

    # Unauthorized WS session to /agent/ws closes cleanly with 1008
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/api/v1/agent/ws/{cid}?session_id=wrong-user"):
            pass
    assert exc_info.value.code == 1008


def test_agent_llm_unavailable_logs_safe_activity_without_leaking_keys():
    headers = _auth_headers("wffail")
    cid = client.post(
        "/api/v1/circuit",
        json={"name": "Offline Fallback", "num_qubits": 1},
        headers=headers,
    ).json()["circuit_id"]

    with patch(
        "app.core.agent.gateway.LLMGateway.execute",
        side_effect=GatewayUnavailableError(
            "gateway_down",
            "Failed calling provider with gsk_secret_token_value",
        ),
    ):
        res = client.post(
            "/api/v1/agent/chat",
            json={"circuit_id": cid, "message": "Explain qubit 0"},
            headers=headers,
        )
    assert res.status_code == 503

    act_res = client.get(f"/api/v1/agent/activity/{cid}", headers=headers)
    assert act_res.status_code == 200
    assert "gsk_secret_token_value" not in act_res.text
    types = [e["event_type"] for e in act_res.json()["items"]]
    assert "request_received" in types
    assert "operation_failed" in types
