# QubitLab Phase 5 Implementation Plan & Repository Inspection Report

## 1. Mandatory Repository Inspection Report

### 1.1 Existing Architecture
QubitLab is a single-repository full-stack web platform pairing a FastAPI + SQLAlchemy + Qiskit Aer + LangGraph backend (`backend/`) with a React + TypeScript + Zustand + Tailwind CSS + Three.js frontend (`frontend/`). In development, Vite proxies `/api` requests to FastAPI (`127.0.0.1:8000`); in production (`backend/Dockerfile`), built frontend static assets are bundled and served directly by FastAPI under a single container.

- **Database & Persistence (`backend/app/db/`):** SQLite via SQLAlchemy (`qubitlab.db` in `data/`), configured with Alembic migrations (`0001_initial_schema.py`, `0002_phase3_simulation.py`, `0003_phase4_agent.py`) plus runtime `_SQLITE_COMPAT_COLUMNS` compatibility checks in `database.py`. Core tables: `projects`, `circuits`, `circuit_history`, `execution_runs`, `simulation_results`, `agent_conversations`, `agent_rate_limits`.
- **Canonical Circuit & Mutation Layer (`backend/app/core/circuit/`):** `Circuit`, `Qubit`, `GateOperation`, `GateType`, `InitialState`, and `GateMetadata` in `models.py`; rule-based `CircuitValidator` in `validator.py`; atomic mutator `CircuitMutationService` in `mutations.py` with version increments, undo rollback, and JSON snapshots saved to `circuit_history`.
- **Quantum Simulation Engine (`backend/app/core/simulation/`):** Qiskit (`qiskit==2.6.2`, `qiskit-aer==0.18.4`) statevector and Aer shot-sampling engine (`engine.py`) returning `SimulationResult`, `MeasurementResult`, and reduced per-qubit `ReducedQubitState` / Bloch vectors (`bloch.py`).
- **AI Agent Architecture (`backend/app/core/agent/`):** OpenAI-compatible multi-provider `ProviderGateway` (`providers.py`, `gateway.py`) with fallback across Groq, IBM watsonx.ai, OpenRouter, Ollama, and LM Studio; SQLite-backed `AgentConversationStore` + `LangGraph` SQLite checkpointer (`memory.py`); token-aware `CircuitContextBuilder` (`context.py`); read-only quantum inspection tools (`tools.py`); and 6-node `QubitLabAgentGraph` (`graph.py`).
- **Frontend Workspace (`frontend/src/`):** Carbon-inspired multi-view shell (`HomeView`, `WorkloadsView`, `LearnDocsView`, workspace canvas) with `circuitStore`, `multiSimStore`, `agentStore`, `settingsStore`, and `uiStore`, bottom panel tabs (`validation`, `inspector`, `agent`), interactive SVG `CircuitEditor`, Three.js `BlochSphereRenderer`, `QuantumStateInspector`, and `AgentChat`.

### 1.2 Relevant Implemented Components (Phases 1–4)
- **Phase 1–2:** Canonical circuit CRUD (`/api/v1/circuit/*`, `/api/v1/projects/*`), `CircuitMutationService` (gate/qubit add/remove/move/replace/param updates, `undo`, `history` log), `CircuitValidator`, interactive circuit composer with drag-and-drop and property editing.
- **Phase 3:** `simulate_circuit`, `simulate_circuit_steps`, `measure_circuit` (`/api/v1/simulation/*`), WebSocket manager at `/api/v1/simulation/ws/{circuit_id}`, auto-simulation hook (`useAutoSimulation`), step execution scrub controls, Bloch sphere 3D canvas, state vector amplitudes & probabilities table.
- **Phase 4:** LangGraph agent (`/api/v1/agent/chat`, `/history/{circuit_id}`, `/clear/{circuit_id}`), provider/settings endpoints (`/api/v1/settings`, `/settings/llm/check`) with secret masking, 8 read-only agent tools (returning sanitized outputs), persistent `agent_conversations`, per-session rate limiting (`agent_rate_limits`), frontend `AgentChat` + `ToolCallCard` + `SettingsPanel`.

### 1.3 Missing Phase 5 Capabilities
1. **Live Agent Activity Monitor:** No real-time event persistence table, no chronological `AgentActivityEvent` stream over WebSocket, and no expandable activity timeline panel with execution durations, statuses, circuit version refs, or safe error details.
2. **Human-in-the-Loop Action Review & Approval:** All agent tools are strictly read-only (`tools.py` has no write tools). There is no `AgentApprovalRequest` model, no staging/validation against current circuit state, no semantic diff preview, no approve/reject workflow, and no stale-version conflict protection (`409 Conflict`) or duplicate approval replay guard.
3. **Circuit Change History & Version Comparison:** Existing `GET /api/v1/circuit/{circuit_id}/history` returns flat `HistoryEntry` items only. Missing: paginated version listing, semantic structural diff between arbitrary versions (added/removed/modified gates, param deltas, control/target wiring changes, qubit config changes), and non-destructive version restore (`version + 1`).
4. **Evidence-Oriented Simulation Viewer:** `MeasurementResult` shot outcomes are computed transiently and discarded rather than persisted (`ExecutionRunModel` lacks `run_type`/`result_json`); `/latest` computes `is_stale` statically as `False`; neither full (small circuits) nor per-qubit density matrices are surfaced in API/UI responses; provenance distinctions (`exact_statevector` vs `sampled_measurement` vs `derived_reduced_state`) are not explicitly badged; `simulation.py` does not broadcast `simulation_started`/`simulation_completed` WebSocket events.
5. **Source Explorer & Operation Traceability:** No persisted `AgentExecution` record linking `execution_id`, workflow nodes, tool calls/inputs/outputs/durations, validation reports, circuit version transitions, simulation refs, approval decisions, and LangGraph checkpoint thread refs.
6. **Export & Sharing:** No OpenQASM 2.0 (`qiskit.qasm2.dumps`), OpenQASM 3.0 (`qiskit.qasm3.dumps`), canonical JSON, simulation CSV/JSON, or Markdown/ASCII execution report export endpoints or UI.
7. **Unified Ownership & Authorization:** `ProjectModel` and `CircuitModel` lack `owner_session_id`; only `AgentConversationModel` scopes by `X-Session-ID`. No session cookie bootstrap or ownership checks on circuits, projects, executions, approvals, exports, or WebSockets.
8. **WebSocket Proxy & Reliability:** `frontend/vite.config.ts` lacks `ws: true` on `/api`, preventing clean WebSocket proxying during Vite dev runs.

### 1.4 Files Likely to Require Modification or Creation
- **Backend New Modules:**
  - `backend/app/api/dependencies.py` (session resolution, ownership enforcement helpers, WS auth)
  - `backend/app/core/circuit/diff.py` (semantic version diff & proposal preview generator)
  - `backend/app/core/circuit/exporter.py` (OpenQASM 2/3, canonical JSON, simulation CSV/JSON, Markdown/ASCII report)
  - `backend/app/api/routers/export.py` (`/api/v1/export/{circuit_id}/*`)
  - `backend/app/db/migrations/versions/0004_phase5_agentic.py` (Alembic Phase 5 migration)
  - New Phase 5 unit and integration tests under `backend/tests/unit/` and `backend/tests/integration/`
- **Backend Modified Modules:**
  - `backend/app/db/models.py`, `backend/app/db/database.py`, `backend/app/db/repositories.py`
  - `backend/app/core/circuit/validator.py`, `backend/app/core/circuit/mutations.py`
  - `backend/app/core/simulation/results.py`, `backend/app/core/simulation/bloch.py`, `backend/app/core/simulation/engine.py`
  - `backend/app/core/agent/prompts.py`, `backend/app/core/agent/tools.py`, `backend/app/core/agent/graph.py`
  - `backend/app/api/ws.py`, `backend/app/api/routers/settings.py`, `backend/app/api/routers/projects.py`, `backend/app/api/routers/circuit.py`, `backend/app/api/routers/simulation.py`, `backend/app/api/routers/agent.py`, `backend/app/main.py`
  - `backend/tests/integration/test_settings_api.py` (update health phase assertion)
- **Frontend New & Modified Modules:**
  - `frontend/vite.config.ts`, `frontend/src/types/{circuit,simulation,agent}.ts`
  - `frontend/src/api/{circuitApi,simulationApi,agentApi}.ts`, `frontend/src/api/exportApi.ts`
  - `frontend/src/store/{agentStore,circuitStore,multiSimStore,uiStore}.ts`, `frontend/src/hooks/useSimulationWebSocket.ts`
  - `frontend/src/components/agent/{AgentChat,ApprovalCard,AgentActivityPanel,SourceTracePanel}.tsx`
  - `frontend/src/components/circuit/{CircuitHistoryPanel,ExportPanel}.tsx`
  - `frontend/src/components/inspector/QuantumStateInspector.tsx`, `frontend/src/components/layout/{BottomPanel,TopNav,WorkspaceLayout}.tsx`
  - Frontend Vitest specs for new Phase 5 components and workflows.

### 1.5 Potential Compatibility Risks & Mitigations
1. **Breaking Legacy Anonymous Tests (`test_circuit_api.py`, `test_circuit_mutations_api.py`, `test_agent_api.py`):** Legacy integration tests call `POST /api/v1/circuit` without session headers and then call `POST /api/v1/agent/chat` *with* `X-Session-ID: test-session-1`, followed by `GET /api/v1/agent/history/{id}` without headers.
   - *Mitigation:* Only bind `owner_session_id` to projects/circuits when an explicit `X-Session-ID` header or `qubitlab_session_id` cookie is presented on creation; enforce `403` whenever `owner_session_id` is non-null and does not match the caller's presented session. Meanwhile, enforce strict session ownership on all `AgentExecution` and `AgentApprovalRequest` records, and provide a cookie-issuing endpoint + `credentials: 'include'` in the frontend so real browser sessions stay tightly bound end-to-end.
2. **Existing `GET /api/v1/circuit/{circuit_id}/history` Return Shape:** Phase 2 integration tests expect a raw JSON list (`List[HistoryEntry]`).
   - *Mitigation:* Keep `GET /history` backwards-compatible and add `GET /versions` (paginated), `GET /compare`, and `POST /restore/{target_version}`.
3. **Sync LangGraph Execution vs Async FastAPI WebSockets:** `run_agent_turn` runs in `anyio.to_thread.run_sync(...)`.
   - *Mitigation:* Bridge real-time `AgentActivityEvent` broadcasts from worker threads back to the FastAPI event loop safely (`asyncio.run_coroutine_threadsafe` / `anyio.from_thread`) while persisting events synchronously to SQLite so REST recovery on reconnect never misses events.
4. **LLM Chain-of-Thought / Secret Leakage:** Reasoning models (`qwen3.8`) may emit `<think>...</think>` blocks; environment holds provider keys.
   - *Mitigation:* Explicitly strip `<think>...</think>` tags from outputs and activity summaries, redact secrets via `redact_secrets()`, and persist only sanitized reasoning summaries and structured tool/validation traces.
5. **Qiskit Aer + Windows Pytest Interactions:** Known Windows faulthandler crash behavior requires running pytest with `-p no:faulthandler` and keeping Aer runtime calls clean.

---

## 2. Phase 5 Incremental Implementation Plan

1. **Milestone 1 — Ownership, DB Schema, Repositories & Alembic (`0004_phase5_agentic`):** Add `owner_session_id`, `run_type`/`result_json`, `AgentExecutionModel`, `AgentActivityEventModel`, `AgentApprovalRequestModel`, repository helpers, atomic approval transition locking, and ownership guards.
2. **Milestone 2 — Semantic Circuit Diff, Restore, Extended Validation & Export:** Build `diff.py`, extend `CircuitValidator` & `CircuitMutationService`, add paginated `/versions`, `/compare`, `/restore/{version}`, and build `exporter.py` + `/api/v1/export/{circuit_id}/*` (QASM 2.0, QASM 3.0, Canonical JSON, Simulation CSV/JSON, Markdown/ASCII Report).
3. **Milestone 3 — Simulation Evidence, Density Matrices & WebSockets:** Persist measurement runs, compute reduced/full density matrices (`<= 3` qubits), expose `/simulation/{circuit_id}/evidence`, compute true `is_stale`, and wire live WebSocket broadcasting across simulation & circuit mutations.
4. **Milestone 4 — Agent Write Proposals, Live Activity Streaming & Human Approval:** Add validated write tools with proposal staging, real-time `AgentActivityEvent` emission, `AgentExecution` traceability, and `approve`/`reject` endpoints with stale-version (`409`) & replay guards + auto-simulation sync.
5. **Milestone 5 — Frontend Phase 5 UI/UX & Workflows:** Update Vite WS proxy, API clients (`credentials: 'include'`), `agentStore`, and add `AgentActivityPanel`, `ApprovalCard`, `SourceTracePanel`, `CircuitHistoryPanel` (diff + restore), `ExportPanel`, and enhanced `QuantumStateInspector` (density matrices + provenance badges) preserving `design.md` Carbon theming.
6. **Milestone 6 — End-to-End Verification & Documentation Sync:** Run full offline backend pytest (`-m "not agent_eval"`), Alembic migration round-trip test, frontend Vitest + production build, and synchronize all project architecture/API/spec docs to verified code.
