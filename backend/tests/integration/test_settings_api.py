"""Integration tests for Phase 4 /api/v1/settings endpoints and secret safety."""

from __future__ import annotations

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_get_settings_returns_no_secrets(monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "gsk_secret_should_never_leak")
    monkeypatch.setattr(settings, "watsonx_api_key", "wx_secret_should_never_leak")
    monkeypatch.setattr(settings, "openrouter_api_key", "sk-or-secret-never-leak")

    res = client.get("/api/v1/settings")
    assert res.status_code == 200
    raw = res.text
    assert "gsk_secret_should_never_leak" not in raw
    assert "wx_secret_should_never_leak" not in raw
    assert "sk-or-secret-never-leak" not in raw

    data = res.json()
    assert "llm_provider" in data
    assert "llm_model" in data
    assert "agent_enabled" in data
    assert "auto_simulate_threshold" in data
    assert "groq_api_key" not in data


def test_settings_llm_check_endpoint():
    mock_result = {
        "provider": "groq",
        "reachable": True,
        "model": "qwen/qwen3.8-27b",
        "latency_ms": 120,
        "message": "Groq API is reachable.",
    }
    with patch("app.core.agent.providers.ProviderFactory.check_connectivity", return_value=mock_result):
        res = client.post("/api/v1/settings/llm/check")

    assert res.status_code == 200
    data = res.json()
    assert data["provider"] == "groq"
    assert data["reachable"] is True
    assert data["latency_ms"] == 120


def test_health_endpoint_reports_phase_6():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "phase": 6, "version": "0.2.0"}
