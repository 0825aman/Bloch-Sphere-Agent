# QubitLab — Roadmap

> **Status:** Implemented (Phases 1–6 Complete — Production-Hardened & Deployment-Ready)  
> **Version:** 3.0 (Phase 6 Roadmap Sync)  
> **Date:** 2026-12-02

---

## Overview

The roadmap is divided into six independently testable phases. Each phase delivers a working, demonstrable slice of the product. No phase requires implementing something from a later phase.

**All phases use only free and open-source technologies.** No paid services, API keys, or cloud subscriptions are required at any phase. External LLM providers are optional and require only user-supplied keys.

---

## Phase 1 — Foundation, Persistence, and Single-Qubit Simulator Integration

### Objectives

- Establish the project repository structure
- Configure the development environment (frontend, backend, SQLite)
- Extract the existing Three.js Bloch sphere into a testable React component
- Implement the backend simulation engine for single-qubit states using Qiskit Aer
- Implement SQLite persistence with the repository layer from day one
- Connect the Bloch sphere visualization to real simulation data
- Prove the full data pipeline: backend Qiskit simulation → REST API → React component → Three.js render

### Zero-Cost Requirement

No external services required. All technology runs locally.

### Features

- Vite + React + TypeScript + Tailwind CSS project initialized
- FastAPI backend initialized with SQLite database
- Single-qubit Bloch sphere rendered as a React component (extracted from `index 1.html`)
- All 13 existing gates supported: X, Y, Z, H, S, S†, T, T†, √X, √X†, Rx, Ry, Rz
- Gate applied → Qiskit simulates → Bloch vector returned from reduced density matrix → Bloch sphere updates
- Bloch vector telemetry: (x, y, z), θ, φ, state label
- Design language preserved: dark slate theme, `#38bdf8` accent color
- Project and circuit CRUD endpoints with SQLite persistence
- Circuit state survives backend restart

### Technical Tasks

- Initialize monorepo directory structure (`frontend/`, `backend/`, `docs/`)
- Set up Vite project with React, TypeScript, Tailwind CSS
- Set up FastAPI with Pydantic, uvicorn, SQLAlchemy, Alembic
- Create SQLite database setup and initial Alembic migration (projects, circuits, circuit_history, simulation_results tables)
- Implement repository layer (`repositories.py`) with SQLite backend
- Extract Three.js Bloch sphere into `BlochSphereRenderer.tsx` using `useEffect`/`useRef`
- Extract coordinate mapping utilities into `blochCoordinates.ts`
- Extract state label recognition into `stateLabels.ts`
- Implement Qiskit simulation engine for single-qubit circuits (`engine.py`)
- Implement Bloch vector computation from reduced density matrix (`bloch.py`)
- Implement `/simulation/single-qubit` REST endpoint
- Implement `/circuit` and `/projects` CRUD endpoints with SQLite persistence
- Connect React component to backend via REST
- Implement basic Zustand store for single-qubit state
- Implement `.env.example` with Ollama configuration as default
- Write unit tests: gate matrix correctness, Bloch vector derivation
- Write regression tests for all 13 existing gates (compare Bloch vector before/after)
- Write persistence test: verify circuit survives backend restart

### Dependencies

- Node.js 20+, Python 3.11+
- Three.js (npm), React, TypeScript, Vite, Tailwind CSS
- FastAPI, Pydantic, Qiskit, Qiskit Aer, uvicorn, SQLAlchemy, Alembic

### Expected Deliverables

- Working local development environment (frontend + backend via `docker-compose up` or manual startup)
- Single-qubit Bloch sphere React component driven by backend Qiskit simulation
- 13 gates working and tested
- Backend single-qubit simulation endpoint
- SQLite database with circuit persistence
- Repository layer ready for Phase 2

### Acceptance Criteria

- Applying X gate to |0⟩ produces |1⟩ Bloch vector (0, 0, −1)
- Applying H gate to |0⟩ produces |+⟩ Bloch vector (1, 0, 0)
- Applying Rz(90°) to |+⟩ produces |+i⟩ Bloch vector (0, 1, 0)
- Bloch sphere renders with correct animation and trail
- All 13 gate regression tests pass
- Creating a circuit via API persists it to SQLite; GET after backend restart returns the circuit

### Testing Requirements

- pytest: unit tests for simulation engine and Bloch vector derivation
- pytest: persistence tests (create circuit, restart server, verify circuit exists)
- React Testing Library: unit tests for BlochSphereRenderer (props in → renders correctly)

### Risks

- Three.js r128 (CDN) vs. npm package differences — resolve with version pinning
- SQLAlchemy JSON column compatibility in SQLite — verify with SQLAlchemy 2.x and SQLite 3.38+

---

## Phase 2 — Multi-Qubit Circuit Editor

### Objectives

- Implement the visual circuit editor supporting multiple qubits
- Support drag-and-drop gate placement from a gate library
- Support controlled gate connections (CNOT, CZ, SWAP)
- Build the full workspace layout (TopNav, LeftPanel, CentralPanel, RightPanel)
- Persist the circuit definition in SQLite via the existing repository layer

### Zero-Cost Requirement

No external services required. All technology runs locally.

### Features

- Visual circuit editor with horizontal quantum wires (React Flow with custom nodes)
- Gate library in left panel (all single-qubit gates + CNOT, CZ, SWAP, CCX)
- Drag-and-drop gate placement with column snapping
- Gate removal and reordering
- CNOT, CZ, SWAP connections with visual control-target lines (custom ControlEdge)
- Multi-qubit register (up to 10 qubits)
- Measurement gates
- Custom rotation angle input per gate (Rx, Ry, Rz parameters)
- Undo/redo (circuit history from SQLite `circuit_history` table)
- Circuit JSON schema v1 implemented and persisted
- Frontend structural circuit validation (invalid qubit refs, missing parameters)
- Settings panel skeleton (LLM provider configuration UI — backend connection in Phase 4)

### Technical Tasks

- Design and implement the workspace layout with Tailwind
- Implement GateLibrary component with drag sources
- Implement CircuitEditor with React Flow (custom GateNode, ControlEdge, MeasurementNode)
- Implement QubitManager component
- Implement circuit Zustand stores (circuitStore.ts, uiStore.ts)
- Implement circuit JSON schema (Pydantic models on backend, TypeScript types on frontend)
- Implement undo/redo with SQLite circuit history (call backend undo/redo endpoints)
- Implement frontend structural validation
- Backend: implement circuit CRUD endpoints (`/circuit`) with SQLite persistence
- Backend: implement Pydantic circuit schema validation
- Backend: implement `/circuit/{id}/undo` and `/circuit/{id}/redo`
- Backend: implement `/circuit/{id}/history`

### Dependencies

- Phase 1 complete
- React Flow library

### Expected Deliverables

- Working circuit editor
- Drag-and-drop gate placement
- Multi-qubit circuit definition persisted in SQLite
- Undo/redo working from SQLite history

### Acceptance Criteria

- User can create a 2-qubit circuit with H and CNOT
- User can drag and place any gate from the library
- User can remove a gate by clicking it
- User can undo and redo placements; undone state is restored from SQLite snapshot
- CNOT displays with correct control-target visual connection
- Circuit JSON is validated on both frontend and backend
- Circuit persists across page refresh

### Testing Requirements

- React Testing Library: drag-and-drop gate placement
- pytest: undo/redo creates and loads correct SQLite snapshots
- Playwright E2E: build Bell state circuit manually

### Risks

- React Flow custom node types for multi-qubit gate connections require careful implementation
- If React Flow layout is insufficient, pivot to custom SVG renderer (documented in ADR-001)

---

## Phase 3 — Quantum Simulation Engine and Visualization Synchronization

### Objectives

- Implement full multi-qubit statevector simulation with Qiskit Aer
- Connect simulation results to all UI modules simultaneously
- Implement per-qubit Bloch sphere visualization from reduced density matrices
- Implement the state inspector panel
- Establish WebSocket infrastructure for real-time state synchronization
- Implement auto-simulation logic (≤ 5 qubits, debounced, valid circuits only)

### Zero-Cost Requirement

No external services required. All technology runs locally.

### Features

- Full statevector simulation for multi-qubit circuits
- Reduced density matrix computation for each qubit
- Bloch sphere per selected qubit (mixed state aware; arrow length = purity)
- State inspector: statevector table, amplitudes, probabilities
- Measurement probability panel
- Entanglement detection and indicator
- WebSocket state synchronization
- Simulation stale indicator when circuit changes
- Auto-simulation for circuits ≤ 5 qubits (debounced 500 ms, valid only)
- Manual Run button always available

### Technical Tasks

- Implement full multi-qubit simulation engine (`engine.py`)
- Implement partial trace and reduced density matrix computation (`bloch.py`)
- Implement Bloch vector extraction from density matrix
- Implement entanglement detection (purity < 1 indicator)
- Implement simulation result schema (`results.py`, Pydantic)
- Implement `/simulation/run` endpoint
- Persist simulation results to SQLite `simulation_results` table
- Implement WebSocket hub (`ws.py`) and event broadcast
- Implement `useWebSocket` hook on frontend
- Update Zustand stores to handle WebSocket events
- Implement per-qubit Bloch sphere panel with qubit selector
- Implement StateVectorTable component
- Implement AmplitudesPanel component
- Implement MeasurementPanel component
- Implement auto-simulation with debounce and validity check
- Implement simulation stale indicator in TopNav

### Dependencies

- Phase 2 complete
- Qiskit, Qiskit Aer (already installed in Phase 1)

### Expected Deliverables

- End-to-end simulation: draw circuit → auto-simulate (≤ 5 qubits) or Run → all panels update
- Bloch spheres show correct mixed states for entangled qubits
- State inspector shows correct amplitudes and probabilities
- Simulation results persist to SQLite

### Acceptance Criteria

- Bell state circuit produces |00⟩ and |11⟩ with probability 0.5 each
- Both qubits show Bloch vector (0, 0, 0) for Bell state (fully mixed)
- Statevector table shows two amplitudes: 0.707 for |00⟩ and |11⟩
- WebSocket delivers simulation_complete event within 2 seconds
- 2-qubit circuit auto-simulates after gate placement (debounced)
- 6-qubit circuit does NOT auto-simulate; Run button required
- Invalid circuit (control = target) does NOT auto-simulate; validation feedback shown instead
- Changing circuit marks simulation as stale

### Testing Requirements

- pytest: Bell state simulation produces correct statevector
- pytest: GHZ state simulation correct for 3 qubits
- pytest: Bloch vector for entangled qubit is (0, 0, 0)
- pytest: auto-simulation threshold logic (5-qubit simulates, 6-qubit does not)
- Playwright E2E: draw Bell state → verify auto-simulation fires → verify state inspector values

### Risks

- Partial trace computation correctness for > 2 qubits needs careful testing
- WebSocket stability on Windows development machines

---

## Phase 4 — Context-Aware AI Agent *(Complete)*

### Objectives

- Implement a server-side LLM Gateway (`providers.py`, `gateway.py`) with Groq (`qwen/qwen3.8-27b`) as primary production provider, optional watsonx/OpenRouter adapters, and Ollama (`qwen2.5:7b`) for local development
- Implement the LangGraph `1.2.25` agent with three-layer hybrid memory (Conversation, Live Circuit Context, `SqliteSaver` Checkpointer)
- Implement the 10 read-only agent tools (`inspect_circuit`, `get_circuit_version`, `get_quantum_state`, `inspect_selected_qubit`, `inspect_bloch_sphere`, `get_measurement_probabilities`, `explain_gate_operation`, `explain_simulation_result`, `validate_circuit`, `simulate_circuit`)
- Implement the Agent chat UI (`AgentChat`) and read-only server Settings & health check modal (`SettingsPanel`)
- Enforce per-user and global rate limits, secret redaction, prompt injection isolation, and graceful quota degradation

### Zero-Cost Requirement

Core development uses free local Ollama or Groq free-tier quotas. No API keys are ever exposed to the frontend; deterministic circuit editing and Qiskit simulation always work independently of LLM availability.

### Features

- Agent chat panel (`BottomPanel` → `AI Agent` tab) with collapsible `ToolCallCard` activity
- Live `ContextAssembler` from canonical SQLite circuit + simulation state within a 2,000-token budget
- LangGraph `StateGraph` with reasoning, read-only tool routing (max 5 calls/turn, `recursion_limit=10`), and `SqliteSaver` checkpointing
- Read-only tools: `inspect_circuit`, `get_circuit_version`, `get_quantum_state`, `inspect_selected_qubit`, `inspect_bloch_sphere`, `get_measurement_probabilities`, `explain_gate_operation`, `explain_simulation_result`, `validate_circuit`, `simulate_circuit`
- Server-side `ProviderFactory`: Groq (primary), IBM watsonx.ai (secondary fallback), OpenRouter (optional), Ollama (dev-only)
- Read-only Settings modal (`SettingsPanel`) showing active backend provider/model and connectivity health check (`GET /api/v1/settings`, `POST /api/v1/settings/llm/check`)
- Circuit-scoped conversation history persisted in SQLite (`GET/DELETE /api/v1/agent/history/{circuit_id}`)
- Per-user (10 req/hr) and global (50 req/day, 200K tokens/day) SQLite rate limiting (`agent_rate_limits`)

### Status & Verification

- ✅ All Phase 4 backend unit & integration tests passing (195 passing with `-m "not agent_eval"`, 10/10 live-LLM `agent_eval` tests passing with `RUN_AGENT_EVAL=1`)
- ✅ Frontend Vitest suite passing (17 tests) and `tsc && vite build` succeeding with 0 errors
- 📄 Architecture documented in `PHASE_4_ARCHITECTURE.md`

---

## Phase 5 — Agentic Interaction, Live Activity Monitoring, Human Approval & Export

**Status: ✅ Implemented** (see [`PHASE_5_ARCHITECTURE.md`](PHASE_5_ARCHITECTURE.md))

### Objectives

- Transform the AI assistant into a transparent, approval-guarded agentic workspace
- Expose live chronological agent activity monitoring over WebSocket + REST recovery
- Stage consequential circuit modifications via validated `AgentApprovalRequest` proposals with semantic diffs and stale-version guards
- Provide circuit version history, semantic comparison, and non-destructive restore
- Surface evidence-oriented simulation results (statevector, full/reduced density matrices, persisted measurements, provenance)
- Provide traceable Source Explorer execution logs and validated OpenQASM 2.0/3.0, JSON, CSV, and Markdown report exports

### Implemented Phase 5 Capabilities

- **Backend Persistence & Ownership:** Alembic migration `0004_phase5_agentic` adding `owner_session_id` (`projects`, `circuits`), `execution_runs` (`run_type`, `result_json`), `agent_executions`, `agent_activity_events`, and `agent_approval_requests`; unified session cookie & header ownership enforcement (`app/api/dependencies.py`, `/api/v1/settings/session`).
- **Staged Agent Write Tools & Approvals:** 20 LangGraph tools (10 Phase 4 read-only + `compare_circuits` + 9 proposal-staged write tools: `add_gate`, `remove_gate`, `replace_gate`, `update_gate_parameters`, `move_gate`, `connect_controlled_gate`, `add_qubit`, `remove_qubit`, `clear_circuit`); atomic `approve`/`reject` endpoints with stale-version `409 Conflict` & duplicate execution prevention.
- **Live Activity & Source Explorer Traceability:** Real-time WebSocket push (`agent_activity`, `approval_requested`, `approval_resolved`, `circuit_updated`, `simulation_started`, `simulation_completed`, `measurement_result`) + REST `/api/v1/agent/activity/{circuit_id}`, `/executions/{circuit_id}`, `/executions/detail/{execution_id}`. Private `<think>` reasoning and secrets are strictly redacted.
- **History, Diff & Restore:** `/api/v1/circuit/{circuit_id}/versions` (paginated), `/compare` (semantic structural diff), and `/restore/{version}` (creates new `version + 1` audit entry).
- **Evidence & Export:** `/api/v1/simulation/{circuit_id}/evidence` (density matrices up to 3 qubits + 2x2 reduced matrices + persisted measurements + explicit provenance), and `/api/v1/export/{circuit_id}/circuit|simulation|report` (OpenQASM 2.0/3.0, JSON, CSV, Markdown + ASCII diagram).
- **Frontend UI:** Inline `ApprovalCard`, `AgentActivityPanel`, `SourceTracePanel`, `CircuitHistoryPanel`, `ExportPanel`, plus `Density Matrix` & provenance indicators in `QuantumStateInspector` and `WorkloadsView`.

### Deferred to Phase 6+

- Multi-user PostgreSQL migration & RBAC accounts beyond session scoping
- Playwright live-browser end-to-end suite and live-model 20-task Ollama evaluation runs (offline unit/integration test suites verified with deterministic scripted models)

---

## Phase 6 — Production Readiness, Deployment, and Documentation

### Objectives

- Harden the application for production use
- Containerize with Docker
- Evaluate free-tier cloud deployment
- Evaluate PostgreSQL migration
- Complete documentation
- Performance optimization
- Comprehensive testing pass

### Zero-Cost Requirement

Docker + docker-compose is always free. Cloud deployment targets evaluated for free-tier suitability. PostgreSQL is optional; SQLite continues to work.

### Features

- Docker configuration (frontend, backend)
- docker-compose for local development
- Environment-based configuration
- Optional PostgreSQL migration (via repository layer; no code changes)
- Error boundaries and graceful error handling in frontend
- Loading states and skeleton screens
- Logging (backend: structlog; frontend: error reporting)
- Performance: optimize simulation for circuits up to 10 qubits
- Responsive design refinement
- Full README and user documentation (including Ollama setup guide)
- Cloud deployment evaluation: Render, Railway, Fly.io free tiers
- Evaluate pgvector/Chroma for documentation retrieval (optional; only if justified)

### Technical Tasks

- Write Dockerfile for backend
- Write Dockerfile for frontend (Nginx static serving)
- Write docker-compose.yml
- Test docker-compose startup on Windows (primary development platform)
- Evaluate Render/Railway/Fly.io free tier resource limits vs. Qiskit Aer requirements
- Optional: implement PostgreSQL migration test (change DATABASE_URL, run alembic upgrade)
- Performance profiling and optimization of simulation engine
- Add structured logging to backend
- Add error boundaries to React components
- Write user documentation (README.md, Ollama setup, settings guide)
- Finalize docker-compose.yml with all services
- Security review: API key handling, prompt injection, input validation

### Dependencies

- Phase 5 complete
- Docker + Docker Desktop (free for personal use)
- Optional: PostgreSQL instance for migration testing

### Expected Deliverables

- Application runs entirely via `docker-compose up`
- Optional cloud URL accessible on a free-tier host
- Complete test suite passing
- User documentation and Ollama setup guide

### Acceptance Criteria

- `docker-compose up` starts all services on a clean Windows machine
- All Phase 1–5 acceptance criteria remain passing
- Circuit state persists across docker restart
- Ollama setup guide is accurate and reproducible
- Backend Dockerfile successfully runs Qiskit Aer without additional configuration

### Testing Requirements

- Full regression test suite
- Docker startup test on clean environment
- Security review: API keys, prompt injection, input validation

### Risks

- Render/Railway/Fly.io free tier RAM may be insufficient for Qiskit Aer (mitigation: docker-compose is always the fallback deployment)
- Docker image size with Qiskit Aer can be large (400–600 MB); use multi-stage builds to reduce

---

### Implemented Phase 6 Production Capabilities

- **Audit & Repo Hygiene:** Completed [`PRODUCTION_READINESS_REPORT.md`](PRODUCTION_READINESS_REPORT.md) and added [`.gitignore`](.gitignore) + [`.dockerignore`](.dockerignore) + root [`.env.example`](.env.example).
- **Security & Session Lifecycle:** Added `SecurityAndObservabilityMiddleware` (OWASP headers, strict `CSP` via `public/theme-init.js`, `HSTS` in prod, `1 MB` payload limits, HTTP rate limiting, wildcard CORS removal in prod) and `user_sessions` revocation/expiry (`0005_phase6_production`, `POST /api/v1/settings/session/revoke`).
- **Database Durability & Linear Migrations:** Connected `0002_phase3_simulation -> 0001` into one linear Alembic chain (`0001 .. 0005`), updated `env.py` to honor `DATABASE_URL`, added `busy_timeout=5000` + composite indexes, and implemented WAL-safe online `sqlite3.Connection.backup()` + `PRAGMA integrity_check` CLI (`scripts/backup_db.py`).
- **Simulation Bounds & Vectorization:** Added `limits.py` (`12` qubits / `500` gates / `64 MB` / `20,000` shots / `4` concurrent / `15s` timeout), optimized `partial_trace_qubit()` from $O(4^N)$ to $O(2^N)$ (`35.16 ms` at 12 qubits), and wired `LLM_REQUEST_TIMEOUT_SECONDS=25.0`.
- **Frontend Optimization & Resilience:** Code-split Vite chunks (`index` JS down 90.6% from `1,042.73 kB` to `98.24 kB`), added `ErrorBoundary`, ARIA tab semantics, configurable `VITE_API_BASE_URL`, disabled-agent banners, and detailed failure badges.
- **Observability, Render & CI:** Added `structlog` JSON request-ID correlation, `/health/live`, `/health/ready`, `/api/v1/metrics`, Nginx WebSocket proxying, multi-stage root [`Dockerfile`](Dockerfile), [`render.yaml`](render.yaml), [`.github/workflows/ci.yml`](.github/workflows/ci.yml), and complete Phase 6 operational documentation.
