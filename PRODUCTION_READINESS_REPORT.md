# QubitLab Phase 6 — Production-Readiness Audit Report

**Audit Date:** 2026-12-02  
**Target Environment:** Public single-container web deployment (Render Web Service + optional Render Persistent Disk) & local Docker Compose.  
**Pre-Phase 6 Baseline Verified:** Backend `210 passed, 10 deselected` (`agent_eval`); Frontend `5 files / 28 tests passed`; production build `dist/assets/index-*.js` at `1,042.73 kB`.

---

## 1. Executive Summary & Audit Findings

QubitLab Phases 1–5 deliver strong core capabilities (canonical circuit validation/mutation ledger, Qiskit Aer statevector/density-matrix/shot simulation, LangGraph agent orchestration with human-in-the-loop approvals, live activity streaming, semantic diffs, and OpenQASM 2/3 exports). However, multiple security, reliability, resource-limit, observability, performance, and deployment gaps must be resolved before public deployment.

| Area | Current State (Implemented) | Gap / Technical Risk | Phase 6 Remediation |
|---|---|---|---|
| **Secret & Git Hygiene** | Secrets read from `.env` server-side; `redact_secrets()` scrubs key patterns. | **No root `.gitignore` or `.dockerignore`** exists. `backend/.env`, `data/*.db`, `node_modules`, and `.venv` risk accidental VCS tracking or Docker image copy. | Add strict `.gitignore` and `.dockerignore`; expand `.env.example` for production. |
| **Authentication & Sessions** | `owner_session_id` + `403`/`1008` checks implemented in Phase 5. | Cookies set by `/settings/session` lack `Secure` flag in prod, have no server-side expiry/revocation table, and anonymous calls do not track session liveness. | Add `user_sessions` table (`0005_phase6_production.py`) with TTL, revocation endpoint (`POST /settings/session/revoke`), and `COOKIE_SECURE` flag. |
| **API Security & Limits** | Pydantic validation and LLM rate ledger exist. | No HTTP security headers (`CSP`, `X-Frame-Options`, `nosniff`, `Referrer-Policy`), no request body size cap, no HTTP simulation/export rate limiter, no strict prod CORS validation. | Add `SecurityAndObservabilityMiddleware` (`X-Request-ID`, body size cap, security headers, global/IP rate limiting, CORS warning/guard). |
| **Quantum Simulation Safety** | Qiskit Aer runs accurately inside backend. | **No memory cap, max-qubit enforcement, concurrency semaphore, or timeout** on Qiskit simulation/shots. Large qubit counts (>20) can OOM a 512 MB Render container. | Enforce configurable `MAX_CIRCUIT_QUBITS=12`, `MAX_SIMULATION_MEMORY_MB=64`, `MAX_CIRCUIT_GATES=500`, `MAX_SIMULATION_SHOTS=20000`, `MAX_CONCURRENT_SIMULATIONS=4`, `SIMULATION_TIMEOUT_SECONDS=15`. |
| **LLM Provider Reliability** | Gateway supports Groq primary + watsonx fallback + OpenRouter + Ollama with retries. | `ChatGroq`/`ChatWatsonx`/`ChatOpenAI`/`ChatOllama` lack explicit request timeouts; quota exhaustion or slow streams could tie up threads. | Wire `LLM_REQUEST_TIMEOUT_SECONDS` cleanly into all `ProviderFactory` clients while keeping retries and secret redaction. |
| **Database & Persistence** | SQLite WAL mode + `PRAGMA foreign_keys=ON`, Alembic `0001..0004`. | Missing `PRAGMA busy_timeout=5000`, missing composite indexes on history/simulation/runs, no verified online SQLite backup/restore tool or test. Render free tier filesystem is ephemeral. | Add composite DB indexes (`0005_phase6_production`), `busy_timeout=5000`, `sqlite3.Connection.backup()` online backup/restore utility + tests, and Render Persistent Disk guidance. |
| **Frontend Performance & UX** | Vite builds single JS chunk `1,042.73 kB` (>500 kB warning). | Zero code-splitting/lazy views, no top-level React `ErrorBoundary`, missing `role="tablist"`/`aria-*` attributes on bottom drawer tabs, hardcoded relative `/api` path without optional `VITE_API_BASE_URL`. | Add `ErrorBoundary`, `React.lazy` + Vite `manualChunks` (`three`, `reactflow`, `vendor`), ARIA tab semantics, LLM-unavailable status clarity, and `VITE_API_BASE_URL` helper. |
| **Observability** | `structlog` used in `gateway.py`. | Standard request logging lacks `X-Request-ID` correlation, only basic `/health` exists (no `/health/live` or `/health/ready`), zero runtime metrics (`metrics` endpoint). | Add structured request/error/mutation/simulation logs with `request_id`, `/health/live`, `/health/ready`, and lightweight `/api/v1/metrics`. |
| **Docker, Render & CI/CD** | Split `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`. | `frontend/nginx.conf` lacks WebSocket upgrade headers on `/api/`; FastAPI does not serve built `frontend/dist`; no single-container root `Dockerfile`, no `render.yaml`, no `.github/workflows/ci.yml`. | Fix `nginx.conf`, add static SPA serving in `main.py` when `FRONTEND_DIST_DIR` exists, create multi-stage root `Dockerfile`, `render.yaml`, and CI pipeline. |
| **Dependency Pinning** | `backend/requirements.txt` pins old versions (`fastapi==0.111.1`, `numpy==1.26.4`) inconsistent with Python 3.14 runtime (`qiskit==2.6.2`). | `pip install` inside Docker or clean CI may fail or resolve conflicting versions. | Align `backend/requirements.txt` with verified compatible pins (`fastapi>=0.115`, `psutil`, etc.) and document Python `3.11+` compatibility. |

---

## 2. Unchanged Core Architecture (Explicitly Preserved)
The following core systems are working well and will remain intact without rewrites:
- `CircuitMutationService` & `CircuitValidator` canonical validation/mutation pipeline.
- Qiskit + Qiskit Aer numerical simulation engine (`simulate_circuit`, `simulate_circuit_steps`, `measure_circuit`, `bloch.py`).
- LangGraph stateful agent workflow (`QubitLabAgentGraph`) and 20-tool staged approval workflow (`ProposalStagingContext`, `AgentApprovalRequestModel`).
- React Flow Circuit Composer canvas and Three.js Bloch Sphere visualization components.
