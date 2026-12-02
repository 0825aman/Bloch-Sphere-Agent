# QubitLab — Technology Stack

> **Status:** Phase 3 complete; Phase 4 planning approved.
> **Version:** 3.0 (Phase 4 provider strategy revision)
> **Date:** 2026-12-02

---

## Zero-Purchase Constraint

Every technology in this stack is free and open-source or uses free-tier quotas. No paid API keys, subscriptions, or cloud services are **required** to run the platform in development. Each entry in the tables below is explicitly evaluated against this constraint.

**Public deployment note:** Free-tier hosted LLM inference (Groq, watsonx) has strict per-day quotas insufficient for unlimited public usage. Any public deployment serving many users requires either a paid plan or explicit capacity planning. This is a known and documented constraint, not a gap in design.

---

## Final Selected Stack

### Frontend

| Technology | Version | Role | Open-Source? | API Key? | Local? | Cost? |
|-----------|---------|------|-------------|---------|-------|-------|
| React | 18.x | UI component framework | Yes (MIT) | No | Yes | Free |
| TypeScript | 5.x | Type safety | Yes (Apache 2.0) | No | Yes | Free |
| Vite | 5.x | Build tool and dev server | Yes (MIT) | No | Yes | Free |
| Tailwind CSS | 3.x | Utility-first styling | Yes (MIT) | No | Yes | Free |
| Three.js | 0.160.x | 3D Bloch sphere rendering | Yes (MIT) | No | Yes | Free |
| React Flow | 11.x | Quantum circuit editor | Yes (MIT) | No | Yes | Free |
| Zustand | 4.x | Client-side state management | Yes (MIT) | No | Yes | Free |
| Zod | 3.x | Runtime schema validation | Yes (MIT) | No | Yes | Free |

### Backend

| Technology | Version | Role | Open-Source? | API Key? | Local? | Cost? |
|-----------|---------|------|-------------|---------|-------|-------|
| Python | 3.11+ | Backend language | Yes (PSF) | No | Yes | Free |
| FastAPI | 0.111+ | REST API + WebSocket framework | Yes (MIT) | No | Yes | Free |
| Pydantic | 2.x | Data validation and serialization | Yes (MIT) | No | Yes | Free |
| uvicorn | 0.29+ | ASGI server | Yes (BSD) | No | Yes | Free |
| SQLAlchemy | 2.x | ORM | Yes (MIT) | No | Yes | Free |
| Alembic | 1.x | Database migrations | Yes (MIT) | No | Yes | Free |
| python-dotenv | 1.x | Environment variable loading | Yes (BSD) | No | Yes | Free |
| structlog | 24.x | Structured logging | Yes (MIT) | No | Yes | Free |

### Database

| Technology | Version | Role | Open-Source? | API Key? | Local? | Cost? |
|-----------|---------|------|-------------|---------|-------|-------|
| SQLite | 3.x | Default database — Phase 1 onwards | Yes (Public Domain) | No | Yes | Free |
| PostgreSQL | 16.x | Optional migration target — Phase 6 | Yes (PostgreSQL License) | No | Yes (self-hosted) | Free |

SQLite is embedded in Python's standard library. No separate installation or service required. It runs as a file (`backend/data/qubitlab.db`) inside the backend process.

PostgreSQL is a future optional migration. It is not required for Phases 1–5. The repository layer ensures migration does not require rewriting business logic.

### Quantum Simulation

| Technology | Version | Role | Open-Source? | API Key? | Local? | Cost? |
|-----------|---------|------|-------------|---------|-------|-------|
| Qiskit | 1.x | Quantum circuit definition and gate library | Yes (Apache 2.0) | No | Yes | Free |
| Qiskit Aer | 0.14+ | Local statevector simulation | Yes (Apache 2.0) | No | Yes | Free |
| NumPy | 1.26+ | Numerical computation | Yes (BSD) | No | Yes | Free |
| SciPy | 1.12+ | Supplementary numerical utilities | Yes (BSD) | No | Yes | Free |

### Agentic AI

| Technology | Version | Role | Open-Source? | API Key? | Deployment | Cost? |
|-----------|---------|------|-------------|---------|-----------|-------|
| LangGraph | **1.2.25** | Stateful agent graph (Phase 4) | Yes (MIT) | No | Both | Free |
| langgraph-checkpoint-sqlite | **3.1.3** | Agent workflow persistence (Phase 4) | Yes (MIT) | No | Both | Free |
| langchain-groq | **1.2.1** | Groq provider adapter | Yes (MIT) | Yes — server-side only | Production | Free tier / paid |
| langchain-ollama | **1.2.0** | Ollama provider adapter | Yes (MIT) | No | Development only | Free |
| langchain-ibm | **1.1.2** | IBM watsonx adapter | Yes (MIT) | Yes — server-side only | Optional fallback | Free Lite tier |
| groq | **1.7.0** | Groq Python SDK | Yes (Apache 2.0) | Yes — server-side only | Production | Free tier |
| ibm-watsonx-ai | **1.9.1** | IBM watsonx Python SDK | Yes (BSD-3) | Yes — server-side only | Optional | Lite tier |
| aiosqlite | ≥0.20 | Async SQLite (required by checkpoint) | Yes (MIT) | No | Both | Free |
| sqlite-vec | ≥0.1.6 | SQLite vector extension (required by checkpoint) | Yes (MIT) | No | Both | Free |

**Important architectural change from v2.0:** Ollama is **no longer the production default**. QubitLab is a hosted public application; users must not need to install local software. The LLM Gateway uses Groq as the primary production provider. Ollama remains the recommended development environment provider.

### Communication

| Technology | Role | Cost? |
|-----------|------|-------|
| REST (HTTP/JSON) | Request/response operations | Free |
| WebSocket (FastAPI built-in) | Real-time state synchronization | Free |

### Deployment

| Technology | Role | Cost? |
|-----------|------|-------|
| Docker | Containerization | Free (Docker Desktop free for personal use) |
| Docker Compose | Local multi-service orchestration | Free |
| Local development | Primary development target | Free |
| Render (free tier) | Optional cloud deployment | Free tier available; evaluate limits before use |
| Railway / Fly.io | Alternative free-tier hosts | Free tiers available |

**Deployment note:** Render's free tier has resource and sleep constraints. The backend runs Qiskit Aer, which has non-trivial memory requirements. Evaluate whether the free tier is sufficient before committing to it. Local docker-compose is always a valid deployment target.

---

## LLM Provider Configuration

### Production: Groq (Primary)

Groq is the primary inference provider for hosted/public deployments. It runs on Groq's LPU hardware and delivers sub-second response times.

**Setup:**
1. Create a free account at [console.groq.com](https://console.groq.com)
2. Generate an API key (free tier available)
3. Set in deployment environment: `LLM_PROVIDER=groq`, `GROQ_API_KEY=...`, `LLM_MODEL=qwen/qwen3.8-27b`

**Recommended models for QubitLab (tool-calling quality):**

| Model ID | Speed | Context | Tool Calling | Free Tier TPD | Notes |
|----------|-------|---------|-------------|--------------|-------|
| `qwen/qwen3.8-27b` | 450 t/s | 131K | ✅ | 200K | Recommended default |
| `openai/gpt-oss-20b` | 1000 t/s | 131K | ✅ | 200K | Fast; cheaper |

**Free tier limits:** 1,000 requests/day, 200,000 tokens/day, 30 RPM. Rate limits are enforced by the LLM Gateway. Groq does not retain user data by default; ZDR available.

**Paid tier:** Upgrade to Groq Developer plan removes the 1K RPD limit. Required before public launch if usage exceeds free quota.

### Production: IBM watsonx.ai (Secondary Fallback)

watsonx.ai Lite tier provides 300,000 tokens/month with no daily limit. Activated only when `WATSONX_API_KEY` and `WATSONX_PROJECT_ID` are set.

**Recommended models:** `mistral-large-instruct-2411` (131K context, tool calling), `granite-4-h-small`

**Setup:**
1. Create IBM Cloud account ([cloud.ibm.com](https://cloud.ibm.com))
2. Provision watsonx.ai Lite project
3. Set: `LLM_PROVIDER=watsonx`, `WATSONX_API_KEY=...`, `WATSONX_PROJECT_ID=...`, `WATSONX_URL=...`

### Development Only: Ollama

Ollama runs open-source models locally. Used for development and testing. Never deployed to production.

**Setup:**
1. Install Ollama from [ollama.com](https://ollama.com)
2. `ollama pull qwen2.5:7b`
3. Set in `.env`: `LLM_PROVIDER=ollama`, `LLM_MODEL=qwen2.5:7b`, `OLLAMA_BASE_URL=http://localhost:11434`

**Recommended local models:**

| Model | Size | Tool Calling | Notes |
|-------|------|-------------|-------|
| `qwen2.5:7b` | 7B | Very good | Recommended for development |
| `llama3.1:8b` | 8B | Good | Alternative |
| `mistral-nemo:12b` | 12B | Good | Higher quality; more RAM |

---

## LLM Provider Abstraction

All providers share the same `BaseChatModel` interface from LangChain. The `ProviderFactory` in `backend/app/core/agent/providers.py` reads configuration and returns the appropriate instance:

```
LLM_PROVIDER options:
  "groq"       → ChatGroq(model=LLM_MODEL, api_key=GROQ_API_KEY)
  "watsonx"    → ChatWatsonx(model_id=LLM_MODEL, project_id=WATSONX_PROJECT_ID, ...)
  "openrouter" → ChatOpenAI(model=LLM_MODEL, base_url="https://openrouter.ai/api/v1", ...)
  "ollama"     → ChatOllama(model=LLM_MODEL, base_url=OLLAMA_BASE_URL)   # dev only
```

The LangGraph agent receives only a `BaseChatModel` and never references a specific provider. Provider switching requires only a `.env` configuration change, not code changes.

**All API keys are exclusively on the backend. The frontend never sees, requests, or handles LLM provider credentials.**

---

## Rationale for Key Choices

### Vite over Next.js

QubitLab is a **single-page application workspace**. Next.js adds server-side rendering, file-based routing, and edge runtime complexity that provides no benefit for a workspace tool where:
- All meaningful content is loaded after session establishment
- Route structure is minimal (effectively one workspace route)
- SEO is not a priority

Vite gives faster HMR, simpler configuration, and no SSR overhead. Both are free.

### React Flow over Custom Canvas

React Flow provides drag-and-drop, zoom/pan, and hit testing out of the box. All gate-specific behavior is implemented through custom `GateNode` and `ControlEdge` components, which are standard React components.

**Acknowledged constraint:** Quantum circuit layout (horizontal parallel wires, gates at integer column positions) must be enforced by locking node Y positions and constraining horizontal drag to column snapping. This is engineering work but not a fundamental technical blocker.

**Fallback:** If React Flow proves too limiting during Phase 2, a custom SVG-based circuit renderer is the documented alternative. The circuit JSON schema is independent of the rendering library.

### Zustand over Redux

Redux's ceremony (reducers, action creators, dispatch) is not justified for this application's size. Zustand's minimal API works well with TypeScript and integrates cleanly with WebSocket event dispatch.

### SQLite over PostgreSQL (Phase 1–5)

SQLite is the correct choice for single-user local development:
- Zero infrastructure: no separate process, no connection configuration
- Embedded in Python's standard library
- Sufficient for single-user concurrent access
- Supports WAL mode for concurrent reads
- Repository layer ensures PostgreSQL migration is a configuration change, not a rewrite

PostgreSQL is evaluated in Phase 6 when justified by production requirements or concurrent users.

### Groq over Ollama as Production Provider

Groq is the production default for a hosted public application because:
- Users should not be required to install local software or download AI models
- The AI experience must work immediately when a user opens the web application
- Groq's free tier provides workable quotas for demonstration and early access
- Sub-second inference latency (450–1000 t/s) provides good UX
- Data is not retained by default; ZDR available
- Switching to watsonx or another provider requires only a `.env` change

Ollama remains the development default because:
- Zero cost, zero API key, unlimited requests in development
- User data never leaves the development machine
- Satisfies the zero-purchase constraint for local development without restriction
- Adequate tool-calling quality with `qwen2.5:7b`

### Qiskit + Qiskit Aer over Alternatives

| Alternative | Why Not |
|------------|---------|
| PennyLane | Primarily ML-quantum; differentiable programming adds unnecessary complexity |
| Cirq | Google-focused; less community tooling for general circuit simulation |
| QuTiP | Open quantum systems library; not a gate-based circuit simulator |
| Custom NumPy | High risk of numerical errors; not appropriate when mature solutions exist |

Qiskit 1.x + Qiskit Aer is chosen because it is free, open-source, accurate, and well-documented. Its `AerSimulator` with `method='statevector'` and `qiskit.quantum_info.partial_trace` provide exactly the simulation capabilities required.

### LangGraph over Direct LLM API Calls

A direct LLM API call cannot:
- Maintain multi-turn tool execution state
- Branch conditionally based on tool results
- Implement validation checkpoints between tool calls
- Pause for user confirmation

LangGraph provides all of this. It is free and open-source.

### Three.js Direct Integration over React Three Fiber

React Three Fiber (R3F) is an excellent React-idiomatic Three.js wrapper, but:
- The existing Bloch sphere implementation is in vanilla Three.js
- Extracting it into R3F would require rewriting the entire scene
- The `useEffect`/`useRef` pattern is well-established and sufficient

Both are free; the choice is based on minimizing unnecessary refactoring.

### FastAPI over Django/Flask

- **Flask:** No async support; workarounds required for WebSocket
- **Django:** Heavy ORM and admin overhead not needed
- **FastAPI:** Native async, Pydantic v2 integration, automatic OpenAPI docs, built-in WebSocket support

All three are free; FastAPI fits this application's requirements best.

---

## Technologies Explicitly Rejected

| Technology | Reason for Rejection |
|-----------|---------------------|
| Next.js | SSR complexity not needed for a workspace SPA |
| React Three Fiber | Would require rewriting existing Three.js code without functional gain |
| Redux | Excessive boilerplate; Zustand is sufficient |
| Flask | No native async or WebSocket support |
| Django | Overkill; not API-focused |
| Cirq | Less suitable for general circuit simulation |
| pgvector | Optional; not needed for core functionality; deferred to Phase 5–6 |
| Microservices | Premature complexity; modular monolith is preferred initially |
| GraphQL | REST + WebSocket is sufficient; GraphQL adds schema complexity without benefit |
| Kubernetes | Overkill for initial deployment; docker-compose is sufficient |
| OpenAI as default | Paid API; violates zero-purchase constraint as a mandatory dependency |
| Google Gemini free tier | Terms restrictions for applications with possible under-18 users; data handling concerns |
| Ollama as production provider | Requires users to install local software — violates the hosted public application requirement |
| Paid cloud database | Violates zero-purchase constraint; SQLite is sufficient |
| Any paid monitoring platform | Violates zero-purchase constraint; structlog is sufficient |
| Redis for rate limiting | Unnecessary infrastructure; SQLite counter tables are sufficient |

---

## Technology Cost Summary

| Component | Cost | Notes |
|-----------|------|-------|
| All frontend libraries | Free | npm packages, MIT licensed |
| All backend libraries | Free | pip packages, open-source licensed |
| Qiskit + Qiskit Aer | Free | Apache 2.0 |
| LangGraph + LangChain | Free | MIT |
| Ollama | Free | MIT; local inference |
| SQLite | Free | Public domain; embedded |
| Docker + Compose | Free | Personal use |
| Development machine | Hardware cost only | Windows 10/11 compatible |
| External LLM providers | User's choice | Optional; user-supplied keys and costs |
| PostgreSQL | Free | Optional Phase 6; self-hosted or managed Postgres via `DATABASE_URL` |
| Render (cloud) | Free / Starter (\$7/mo) | Single-container Docker Blueprint (`render.yaml`); Starter + `/var/data` Persistent Disk recommended for durable SQLite |

---

## Phase 6 Runtime, Observability & Container Additions

- **Structured Logging & Telemetry:** `structlog>=24.4.0,<26.0` (UTC ISO JSON in production with `request_id` contextvars) and `psutil>=6.0.0,<8.0` process RSS/CPU metrics exposed via `GET /api/v1/metrics`.
- **Server-Side Dependency Bounds:** `backend/requirements.txt` aligned to Python `3.11+` / `3.12` (Docker) / `3.14` (local dev) with verified `pip check` resolution (`fastapi>=0.115`, `qiskit>=1.1`, `qiskit-aer>=0.14.2`, `langgraph>=0.2`, `sqlalchemy>=2.0.31`, `alembic>=1.13.2`).
- **Frontend Code Splitting:** Vite `manualChunks` isolates `vendor-react`, `vendor-xyflow`, and `vendor-three` alongside `React.lazy` views/panels, keeping entry JS (`index-*.js`) at `98.24 kB` (`27.54 kB` gzip).
- **Single-Container Hosting:** Root multi-stage [`Dockerfile`](Dockerfile) builds Vite assets in `node:20-alpine`, runs non-root `qubitlab` on `python:3.12-slim` with [`backend/start.sh`](backend/start.sh), and serves static assets via FastAPI `FRONTEND_DIST_DIR`. GitHub Actions [`.github/workflows/ci.yml`](.github/workflows/ci.yml) validates backend, frontend, migrations, backups, and container builds.
