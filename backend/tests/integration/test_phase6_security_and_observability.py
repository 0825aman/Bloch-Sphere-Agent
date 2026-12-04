"""Integration tests for Phase 6 security headers, rate limiting, payload caps, session lifecycle & observability."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
import pytest
from starlette.websockets import WebSocketDisconnect

from app.api.middleware.security import http_rate_limiter
from app.config import settings
from app.db.database import SessionLocal
from app.db.models import UserSessionModel
from app.main import app


def test_security_headers_correlation_id_and_health_probes(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    with TestClient(app) as client:
        res = client.get("/health/live", headers={"X-Request-ID": "req-audit-123"})
        assert res.status_code == 200
        assert res.json() == {"status": "live"}
        assert res.headers["x-request-id"] == "req-audit-123"
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["x-frame-options"] == "DENY"
        assert "strict-transport-security" in res.headers
        assert "content-security-policy" in res.headers

        ready = client.get("/health/ready")
        assert ready.status_code == 200
        rdata = ready.json()
        assert rdata["status"] == "ready"
        assert rdata["checks"]["database"] == "ok"
        assert rdata["checks"]["quantum_engine"] == "ok"

        met = client.get("/api/v1/metrics")
        assert met.status_code == 200
        mdata = met.json()
        assert "http" in mdata
        assert "simulation" in mdata
        assert "realtime" in mdata


def _register_and_login(client: TestClient, tag: str) -> str:
    email = f"p6sec_{tag}_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": f"Sec {tag}", "email": email, "password": "Password1"},
    )
    assert reg.status_code == 201
    code = reg.json()["dev_verification_code"]
    ver = client.post("/api/v1/auth/verify-email", json={"email": email, "code": code})
    assert ver.status_code == 200
    return ver.json()["session_id"]


def test_request_body_size_limit_and_http_rate_limit(monkeypatch):
    client = TestClient(app)
    sid = _register_and_login(client, "rl")
    monkeypatch.setattr(settings, "max_request_body_bytes", 256)
    huge_payload = {"name": "A" * 1024, "num_qubits": 1}
    res_big = client.post("/api/v1/circuit", json=huge_payload, headers={"X-Session-ID": sid})
    assert res_big.status_code == 413
    assert res_big.json()["error"] == "PAYLOAD_TOO_LARGE"

    monkeypatch.setattr(settings, "max_request_body_bytes", 1_048_576)
    http_rate_limiter.reset()
    monkeypatch.setattr(settings, "http_rate_limit_per_minute", 3)
    try:
        for _ in range(3):
            ok = client.post(
                "/api/v1/circuit",
                json={"name": "Rate Test", "num_qubits": 1},
                headers={"X-Session-ID": sid},
            )
            assert ok.status_code == 201
        blocked = client.post(
            "/api/v1/circuit",
            json={"name": "Blocked", "num_qubits": 1},
            headers={"X-Session-ID": sid},
        )
        assert blocked.status_code == 429
        assert blocked.json()["error"] == "RATE_LIMITED"
        assert "retry-after" in blocked.headers
    finally:
        http_rate_limiter.reset()


def test_session_lifecycle_revocation_and_expiration():
    with TestClient(app) as client:
        sid = _register_and_login(client, "life1")

        created = client.post(
            "/api/v1/circuit",
            json={"name": "Session Owned", "num_qubits": 1},
            headers={"X-Session-ID": sid},
        )
        assert created.status_code == 201
        cid = created.json()["circuit_id"]

        # Revoke session server-side -> both REST & WebSocket reject caller cleanly
        rev = client.post("/api/v1/settings/session/revoke", headers={"X-Session-ID": sid})
        assert rev.status_code == 200
        assert rev.json()["revoked"] is True

        denied = client.get(f"/api/v1/circuit/{cid}", headers={"X-Session-ID": sid})
        assert denied.status_code == 401
        assert denied.json()["detail"]["error"] == "SESSION_REVOKED"

        with pytest.raises(WebSocketDisconnect) as ws_exc:
            with client.websocket_connect(f"/api/v1/simulation/ws/{cid}?session_id={sid}"):
                pass
        assert ws_exc.value.code == 1008

        # Mint another authenticated session and manually expire it in DB -> 401 SESSION_EXPIRED
        sid2 = _register_and_login(client, "life2")
        c2 = client.post(
            "/api/v1/circuit",
            json={"name": "Exp Test", "num_qubits": 1},
            headers={"X-Session-ID": sid2},
        ).json()["circuit_id"]
        db = SessionLocal()
        try:
            row = db.query(UserSessionModel).filter(UserSessionModel.session_id == sid2).first()
            assert row is not None
            row.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1)
            db.commit()
        finally:
            db.close()

        exp_resp = client.get(f"/api/v1/circuit/{c2}", headers={"X-Session-ID": sid2})
        assert exp_resp.status_code == 401
        assert exp_resp.json()["detail"]["error"] == "SESSION_EXPIRED"


def test_production_cors_strips_wildcard(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "cors_origins", "https://qubitlab.onrender.com,*")
    assert settings.cors_origins_list == ["https://qubitlab.onrender.com"]
    assert settings.effective_cookie_secure is True


def test_readiness_returns_503_when_database_unavailable_and_json_logging(monkeypatch, capsys):
    from app.core.observability.logging_config import configure_logging
    import json as _json

    http_rate_limiter.reset()
    monkeypatch.setattr(settings, "log_json", True)
    configure_logging(settings)

    with TestClient(app) as client:
        with monkeypatch.context() as mp:
            mp.setattr("app.main.ping_database", lambda: False)
            degraded = client.get("/health/ready")
            assert degraded.status_code == 503
            djson = degraded.json()
            assert djson["status"] == "degraded"
            assert djson["checks"]["database"] == "unavailable"

        # Structured JSON log emission includes X-Request-ID correlation across operations
        obs_sid = _register_and_login(client, "obs")
        headers = {"X-Session-ID": obs_sid, "X-Request-ID": "trace-obs-999"}
        c = client.post("/api/v1/circuit", json={"name": "Obs Test", "num_qubits": 1}, headers=headers)
        cid = c.json()["circuit_id"]
        client.post(
            f"/api/v1/circuit/{cid}/gates",
            json={"gate_type": "H", "target_qubit_id": "q0", "step": 0},
            headers=headers,
        )
        client.post("/api/v1/simulation/run", json={"circuit_id": cid}, headers=headers)

    out = capsys.readouterr().out
    json_lines = [line for line in out.splitlines() if line.strip().startswith("{")]
    parsed = [_json.loads(line) for line in json_lines]
    events = [entry.get("event") for entry in parsed]
    assert "circuit.mutated" in events
    assert "simulation.completed" in events
    assert any(entry.get("request_id") == "trace-obs-999" for entry in parsed)
    # Restore non-JSON dev logger for remaining tests
    monkeypatch.setattr(settings, "log_json", False)
    configure_logging(settings)


def test_docs_routes_allow_swagger_assets_while_preserving_strict_csp():
    with TestClient(app) as client:
        strict_res = client.get("/health/live")
        strict_csp = strict_res.headers["content-security-policy"]
        assert "script-src 'self';" in strict_csp
        assert "cdn.jsdelivr.net" not in strict_csp

        docs_res = client.get("/docs")
        assert docs_res.status_code == 200
        assert "SwaggerUIBundle" in docs_res.text
        docs_csp = docs_res.headers["content-security-policy"]
        assert "https://cdn.jsdelivr.net" in docs_csp
        assert "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net;" in docs_csp

        redoc_res = client.get("/redoc")
        assert redoc_res.status_code == 200
        assert "https://cdn.jsdelivr.net" in redoc_res.headers["content-security-policy"]
