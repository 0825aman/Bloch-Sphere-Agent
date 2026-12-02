# QubitLab Environment Variables Reference

All runtime secrets belong **exclusively on the backend** (`backend/.env` locally or hosting secret env vars in Render). Never place secret API keys in `VITE_*` variables, which are embedded into client JavaScript bundles at build time.

---

## 1. Runtime Security & Networking (Backend)

| Variable | Default (`config.py`) | Production Example | Description |
|---|---|---|---|
| `ENVIRONMENT` | `development` | `production` | Controls HSTS, secure cookie enforcement, JSON logging, and wildcard CORS stripping (`development \| production \| test`). |
| `COOKIE_SECURE` | `false` | `true` | Forces `Secure` flag on `qubitlab_session_id` cookie (`effective_cookie_secure` is `True` whenever `ENVIRONMENT=production`). |
| `SESSION_TTL_HOURS` | `168` | `168` | Lifetime of issued server session records (`user_sessions` table). |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:3000` | `https://qubitlab.onrender.com` | Comma-separated allowed origins (`*` automatically stripped when `ENVIRONMENT=production`). |
| `FRONTEND_DIST_DIR` | `""` | `/app/frontend/dist` | When set to an existing Vite `dist` directory, FastAPI serves the SPA static bundle on the same origin. |
| `HOST` | `0.0.0.0` | `0.0.0.0` | Server bind address. |
| `PORT` | `8000` | `$PORT` (set by Render) | Listening HTTP port honored by `uvicorn` and `backend/start.sh`. |
| `MAX_REQUEST_BODY_BYTES` | `1048576` | `1048576` | Max JSON request payload size before `413 PAYLOAD_TOO_LARGE`. |
| `HTTP_RATE_LIMIT_PER_MINUTE` | `240` | `240` | Sliding-window per-IP per-route-group HTTP limit (`429 RATE_LIMITED`). |

---

## 2. Database & Online Backups (Backend)

| Variable | Default (`config.py`) | Production Example | Description |
|---|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/qubitlab.db` | `sqlite:////var/data/qubitlab.db` | SQLAlchemy connection string (supports SQLite or `postgresql+...` URLs via `repositories.py` + `alembic`). |
| `DB_BACKUP_DIR` | `./data/backups` | `/var/data/backups` | Directory where `scripts/backup_db.py backup` stores verified SQLite snapshots. |
| `DB_BACKUP_RETENTION` | `5` | `5` | Number of newest backup files retained after automatic pruning. |

---

## 3. Quantum Simulation & Resource Limits (Backend)

| Variable | Default (`config.py`) | Production Example | Description |
|---|---|---|---|
| `MAX_CIRCUIT_QUBITS` | `12` | `12` | Max qubits permitted at circuit creation, `add_qubit`, and simulation (`422 QUBIT_LIMIT_EXCEEDED`). |
| `MAX_CIRCUIT_GATES` | `500` | `500` | Max gates per circuit (`422 GATE_LIMIT_EXCEEDED`). |
| `MAX_SIMULATION_MEMORY_MB` | `64.0` | `64` | Upper bound on estimated $2^N \times 16$ byte complex statevector memory (`422 MEMORY_LIMIT_EXCEEDED`). |
| `MAX_SIMULATION_SHOTS` | `20000` | `20000` | Max shots on `/api/v1/simulation/measure` (`422 SHOT_LIMIT_EXCEEDED`). |
| `MAX_CONCURRENT_SIMULATIONS` | `4` | `4` | Concurrency semaphore slots protecting worker threads (`429 CONCURRENCY_LIMIT_EXCEEDED`). |
| `SIMULATION_TIMEOUT_SECONDS` | `15.0` | `15.0` | Wall-clock timeout per simulation job (`504 SIMULATION_TIMEOUT`). |
| `AUTO_SIMULATE_THRESHOLD` | `5` | `5` | Max qubits triggering automatic debounced frontend simulation on edit. |
| `SIMULATION_DEBOUNCE_MS` | `500` | `500` | Frontend auto-simulation debounce window in milliseconds. |

---

## 4. Server-Side LLM Gateway & Agent Controls (Backend)

| Variable | Default (`config.py`) | Production Example | Secret? | Description |
|---|---|---|---|---|
| `AGENT_ENABLED` | `true` | `true` | No | Enables/disables AI endpoints while preserving all manual circuit & simulation workflows. |
| `LLM_PROVIDER` | `groq` | `groq` | No | Active primary provider (`groq \| watsonx \| openrouter \| ollama`). |
| `LLM_MODEL` | `qwen/qwen3.8-27b` | `qwen/qwen3.8-27b` | No | Model identifier passed to `ProviderFactory`. |
| `LLM_REQUEST_TIMEOUT_SECONDS` | `25.0` | `25.0` | No | Explicit HTTP client request timeout applied to LLM calls. |
| `GROQ_API_KEY` | `""` | *(Render Secret)* | **Yes** | Primary server-side Groq API key (`sync: false` in `render.yaml`). |
| `WATSONX_API_KEY` | `""` | *(Optional Secret)* | **Yes** | Optional IBM watsonx.ai fallback API key. |
| `WATSONX_PROJECT_ID` | `""` | *(Optional)* | No | IBM watsonx.ai project ID paired with `WATSONX_API_KEY`. |
| `WATSONX_URL` | `https://us-south.ml.cloud.ibm.com` | `https://us-south.ml.cloud.ibm.com` | No | IBM Cloud region endpoint. |
| `OPENROUTER_API_KEY` | `""` | *(Optional Secret)* | **Yes** | Optional OpenRouter adapter key. |
| `OPENAI_API_KEY` | `""` | `""` | **Yes** | Optional OpenAI-compatible key. |
| `GEMINI_API_KEY` | `""` | `""` | **Yes** | Optional Gemini key field in `Settings`. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | *(Dev only)* | No | Local development Ollama endpoint; never used in Render hosting. |
| `AGENT_MAX_REQUESTS_PER_USER_PER_HOUR` | `30` | `30` | No | Per-session hourly LLM gateway request cap. |
| `AGENT_MAX_REQUESTS_PER_DAY_GLOBAL` | `200` | `200` | No | Daily global gateway request budget. |
| `AGENT_GLOBAL_DAILY_TOKEN_BUDGET` | `200000` | `200000` | No | Daily global token budget tracked in SQLite. |
| `AGENT_CONTEXT_TOKEN_BUDGET` | `2000` | `2000` | No | Context assembler token budget for live circuit context. |
| `AGENT_MAX_TOOL_CALLS` | `5` | `5` | No | Tool-call iteration cap per user prompt. |
| `AGENT_RECURSION_LIMIT` | `16` | `16` | No | LangGraph graph recursion guard. |
| `AGENT_HISTORY_WINDOW` | `8` | `8` | No | Max prior messages loaded into Layer A agent memory. |
| `AGENT_CHECKPOINT_DB_PATH` | `./data/qubitlab.db` | `/var/data/qubitlab.db` | No | SQLite file path used by LangGraph `SqliteSaver`. |

---

## 5. Observability & Frontend Variables

| Variable | Default | Scope | Description |
|---|---|---|---|
| `LOG_LEVEL` | `INFO` | Backend | Python logging & `structlog` threshold (`DEBUG \| INFO \| WARNING \| ERROR`). |
| `LOG_JSON` | `false` (`true` when `ENVIRONMENT=production`) | Backend | Forces structured single-line JSON output when `true`. |
| `VITE_API_BASE_URL` | `""` (same-origin) | Frontend (Build time) | Optional API/WS base origin override resolved via `frontend/src/api/base.ts` for split-origin static hosting; leave empty for single-container Render or Nginx proxy. |
