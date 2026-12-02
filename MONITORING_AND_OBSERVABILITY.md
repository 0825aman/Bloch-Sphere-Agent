# QubitLab Monitoring & Observability Guide

QubitLab uses free, open-source in-process structured logging (`structlog`), health probes (`/health`, `/health/live`, `/health/ready`), request correlation (`X-Request-ID`), and lightweight process/workload metrics (`/api/v1/metrics`) powered by Python stdlib + `psutil`. Zero commercial APM agents or paid logging SaaS subscriptions are required.

---

## 1. Request Correlation & Structured Logging (`structlog`)

Configured in [`backend/app/core/observability/logging_config.py`](backend/app/core/observability/logging_config.py):

- **Format:**
  - `ENVIRONMENT=production` or `LOG_JSON=true` -> single-line UTC ISO JSON logs (`structlog.processors.JSONRenderer`) ready for Render Log Streams or container stdout collectors.
  - `ENVIRONMENT=development` -> readable key-value console logs (`ConsoleRenderer`).
- **Automatic Request Correlation:** `SecurityAndObservabilityMiddleware` validates incoming `X-Request-ID` headers (or generates a 32-char UUID hex), binds `request_id` into `structlog.contextvars`, returns `X-Request-ID` and `X-Response-Time-Ms` on every HTTP response, and clears context on completion.
- **Emitted Key Events:**
  - `app.startup_complete` / `app.shutdown_complete`
  - `config.wildcard_cors_ignored_in_production`
  - `http.request` (`method`, `path`, `status_code`, `duration_ms`, `request_id`) — excludes `/health/live` probe noise
  - `http.rate_limited` / `http.unhandled_exception` (secret-redacted)
  - `circuit.mutated` (`circuit_id`, `circuit_version`, `num_qubits`, `num_gates`, `invalidated_approvals`)
  - `simulation.completed` (`circuit_id`, `circuit_version`, `run_id`, `execution_time_ms`, `is_entangled`)
  - `export.generated` (`artifact`, `format`, `circuit_id`, `circuit_version`)
  - `agent.gateway_success` / gateway fallback & retry logs (`provider`, `model`, `latency_ms`, `tokens_used`)

---

## 2. Health Probes

| Endpoint | Purpose | Healthy Response | Degraded Response |
|---|---|---|---|
| `GET /health` | Basic platform metadata | `200 {"status": "ok", "phase": 6, "version": "0.2.0"}` | — |
| `GET /health/live` | Container / Docker liveness probe (zero DB/Qiskit overhead) | `200 {"status": "live"}` | Process unreachable |
| `GET /health/ready` | Render `healthCheckPath` & Compose readiness check (verifies SQLite/Postgres `SELECT 1` + Qiskit `QuantumCircuit` smoke check) | `200 {"status": "ready", "checks": {"database": "ok", "quantum_engine": "ok", "agent_enabled": ...}}` | `503 {"status": "degraded", "checks": {"database": "unavailable", ...}}` |

---

## 3. Runtime Metrics Endpoint (`GET /api/v1/metrics`)

Implemented in [`backend/app/core/observability/metrics.py`](backend/app/core/observability/metrics.py) and exposed at `/api/v1/metrics`:

```json
{
  "uptime_seconds": 142.35,
  "http": {
    "requests_total": 48,
    "errors_4xx": 2,
    "errors_5xx": 0,
    "error_rate": 0.0417,
    "avg_latency_ms": 14.22
  },
  "simulation": {
    "runs_total": 12,
    "failures_total": 0,
    "active_simulations": 0,
    "avg_duration_ms": 8.45
  },
  "agent": {
    "turns_total": 4,
    "failures_total": 0,
    "tokens_total": 412
  },
  "realtime": {
    "active_websocket_connections": 1,
    "active_sessions": 2
  },
  "database": {
    "errors_total": 0
  },
  "process": {
    "rss_memory_mb": 102.4,
    "cpu_percent": 0.0,
    "num_threads": 6
  }
}
```

---

## 4. Operational Alerting Guidance (Logs & Probes)

| Signal | Threshold / Condition | Action |
|---|---|---|
| `/health/ready` returns `503` | `checks.database == "unavailable"` | Inspect DB disk space (`df -h` on `/var/data`), permissions, or Postgres URL |
| Process RSS > `400 MB` | Approaching 512 MB Free/Starter container cap | Verify `MAX_CIRCUIT_QUBITS<=12` and `MAX_CONCURRENT_SIMULATIONS<=4` |
| `simulation.failures_total` spikes | `422` / `429` / `504` | Check `SIMULATION_TIMEOUT_SECONDS` and abusive payload logs filtered by `request_id` |
| `agent.failures_total` rises | Provider quota/network errors | Check `GET /api/v1/settings/llm/check` & server logs; circuit editor & simulator remain unaffected |
