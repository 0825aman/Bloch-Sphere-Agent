# QubitLab Security Architecture & Audit Summary

## 1. Secret Management & LLM Credential Isolation
- **Strict Server-Side Storage:** Provider keys (`GROQ_API_KEY`, `WATSONX_API_KEY`, `WATSONX_PROJECT_ID`, `OPENROUTER_API_KEY`, `OPENAI_api_key`, `GEMINI_API_KEY`) live solely in backend environment variables (`backend/.env` or hosting dashboard secrets).
- **Zero Client Exposure:** `GET /api/v1/settings` returns `PublicSettingsResponse` (provider name, model name, non-secret quota bounds, boolean configured provider list). Keys are never sent to the browser or stored in `localStorage`.
- **Log & Trace Redaction:** `redact_secrets()` in `backend/app/core/agent/providers.py` scrubs Groq (`gsk_*`), OpenAI (`sk-*`), and bearer token patterns across exception messages, `AgentExecution` records, `AgentActivityEvent` rows, and `structlog` outputs. Private chain-of-thought `<think>...</think>` blocks are stripped by `strip_private_reasoning()`.
- **Repo & Build Hygiene:** Root [`.gitignore`](.gitignore) and [`.dockerignore`](.dockerignore) block `.env`, `backend/.env`, SQLite `*.db` files, backups, `.venv/`, and `node_modules/` from commits and Docker images.

---

## 2. Session Lifecycle & Resource Ownership
- **Server-Tracked Sessions (`user_sessions`):** Alembic migration `0005_phase6_production` introduces `UserSessionModel` with `session_id`, `created_at`, `expires_at` (`SESSION_TTL_HOURS`, default `168`), `last_seen_at`, and `revoked_at`.
- **Cookie Security:** `POST /api/v1/settings/session` sets the `qubitlab_session_id` cookie with `httponly=True`, `samesite="lax"`, and `secure=settings.effective_cookie_secure` (automatically `True` whenever `ENVIRONMENT=production` or `COOKIE_SECURE=true`).
- **Session Revocation & Expiry:** `POST /api/v1/settings/session/revoke` marks `revoked_at` server-side and expires the cookie. Revoked or expired sessions fail immediately with `401 SESSION_REVOKED` / `401 SESSION_EXPIRED` across REST endpoints (`validate_session_lifecycle` in `app/api/dependencies.py`) and close WebSocket handshakes cleanly with `1008 Policy Violation` (`is_ws_session_valid`).
- **Ownership Isolation:** Projects, circuits, versions, simulations, exports, execution traces, approvals, and WebSocket streams verify ownership against `owner_session_id` (`403` / `1008` on cross-session access).

---

## 3. HTTP Middleware Hardening & Transport Controls

Implemented in [`backend/app/api/middleware/security.py`](backend/app/api/middleware/security.py) as an ASGI middleware (bypassing buffering for WebSocket upgrades while protecting all HTTP endpoints):

| Control | Enforcement |
|---|---|
| **Security Headers** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `X-XSS-Protection: 0` |
| **Content Security Policy (CSP)** | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: blob:; connect-src 'self' ws: wss:; worker-src 'self' blob:; frame-ancestors 'none'` *(Theme init moved from inline `<script>` to static `public/theme-init.js` so `script-src 'self'` stays strict)* |
| **HSTS** | `Strict-Transport-Security: max-age=31536000; includeSubDomains` automatically appended when `ENVIRONMENT=production` |
| **CORS Protection** | Wildcard `*` origin automatically stripped in `settings.cors_origins_list` when `ENVIRONMENT=production` (`allow_credentials=True` safe) |
| **Request Payload Cap** | `MAX_REQUEST_BODY_BYTES` (default `1,048,576` bytes / 1 MB) enforced on both `Content-Length` header and streamed ASGI body -> `413 PAYLOAD_TOO_LARGE` |
| **Sliding-Window HTTP Rate Limit** | `HTTP_RATE_LIMIT_PER_MINUTE` (default `240` req/min per IP & route group across `/circuit`, `/simulation`, `/agent`, `/export`, `/projects`) -> `429 RATE_LIMITED` + `Retry-After` |
| **Sanitized 500 Errors** | Unhandled exceptions return generic `{"error": "INTERNAL_ERROR", "request_id": "..."}` while logging redacted error details server-side |

---

## 4. Quantum Circuit, Simulation & Agent Safeguards
- **Same Validated Service Layer:** All manual UI actions and approved agent proposals mutate circuits exclusively through `CircuitMutationService` + `CircuitValidator` (`backend/app/core/circuit/mutations.py`).
- **Human-in-the-Loop Gate:** Agent write tools stage proposals into isolated `ProposalStagingContext` / `agent_approval_requests` and NEVER mutate persisted circuits without explicit human `POST /api/v1/agent/approvals/{approval_id}/approve`. Stale-version conflicts and replay clicks return `409 Conflict`.
- **Prompt Injection Defense:** Circuit metadata and tool outputs pass through XML/tag escaping (`sanitize_tool_output`), read-only context framing, `agent_max_tool_calls=5`, and `agent_recursion_limit=10`.
- **Abuse / DoS Bounds:** Strict caps (`MAX_CIRCUIT_QUBITS=12`, `MAX_CIRCUIT_GATES=500`, `MAX_SIMULATION_MEMORY_MB=64`, `MAX_SIMULATION_SHOTS=20000`, `MAX_CONCURRENT_SIMULATIONS=4`, `SIMULATION_TIMEOUT_SECONDS=15.0`, `LLM_REQUEST_TIMEOUT_SECONDS=25.0`).

---

## 5. Dependency Audit Status
- **Python (`pip check`):** `No broken requirements found.` (`backend/requirements.txt` aligned to Python 3.11+ / 3.12 / 3.14 compatible ranges).
- **Frontend (`npm audit --omit=dev`):** Reported **1 high severity advisory**: `zod <4.6.6` (`GHSA-mrhx-c7xc-m3w5`, installed `zod@3.25.76`; upgrade to `4.6.7` requires a semver-major update). Since `zod` is not invoked on untrusted external schemas in QubitLab's client runtime (API contracts are validated server-side via Pydantic v2), upgrading `zod` to `4.x` is tracked as a scheduled dependency bump rather than applying an unverified `--force` major upgrade during hardening.
