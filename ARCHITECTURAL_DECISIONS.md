# QubitLab — Architectural Decisions

> **Status:** Implemented (Phases 1–6 Complete — Includes Phase 6 Production ADRs)  
> **Version:** 3.0 (Phase 6 ADR Sync)  
> **Date:** 2026-12-02

---

## ADR-001: React Flow vs. Custom Canvas for Circuit Editor

**Status:** Decided — React Flow with custom nodes and edges

**Context:**

The quantum circuit editor must display quantum wires as horizontal lines, place gate symbols at column positions, draw vertical control-target connections for multi-qubit gates (CNOT, CZ, SWAP), and support drag-and-drop gate placement.

The two realistic options are:
1. **React Flow** — a production-ready, open-source node/edge graph library for React
2. **Custom SVG/Canvas** — a fully custom implementation

**Evaluation:**

| Criterion | React Flow | Custom Canvas |
|-----------|-----------|---------------|
| Drag-and-drop | Built-in | Must implement |
| Zoom and pan | Built-in | Must implement |
| Gate placement | Custom node types | Custom |
| Control connections | Custom edge types | Custom |
| Development time | Low | High |
| Flexibility | Medium (constrained by graph model) | Maximum |
| Performance | Good for < 100 nodes | Better for large circuits |
| Open-source / free | Yes (MIT) | N/A |

**Decision:**

React Flow is chosen. Gate-specific behavior is implemented through custom `GateNode`, `ControlEdge`, and `MeasurementNode` components. Quantum circuit layout (strictly horizontal wires, integer column positions) is enforced by:
- Locking node Y positions to qubit wire rows
- Restricting horizontal drag to column snapping using React Flow's `onNodeDragStop`
- Using custom edge types for control-target connections

This is engineering work but not a fundamental technical blocker. The circuit's mathematical representation (the circuit JSON schema) is fully independent of the React Flow rendering layer.

**Fallback:** If React Flow proves too limiting during Phase 2 development, a custom SVG-based circuit renderer is the documented alternative. The backend and state management layers require no changes in that scenario.

---

## ADR-002: Vite vs. Next.js for Frontend

**Status:** Decided — Vite

**Context:**

QubitLab is a workspace application. Users open it, work in a session, and their state is entirely client-side (or backed by WebSocket/REST). There is no meaningful SEO, no server-rendered pages, and no route-based data fetching.

**Decision:**

Vite is chosen for its faster HMR, simpler configuration, and absence of SSR complexity. Next.js is explicitly rejected because:
- SSR adds complexity for a workspace that has no content to render server-side
- Next.js routing (file-based) is overkill for an application with effectively one route
- The App Router and RSC model create friction when integrating Three.js and WebSocket hooks

Both are free; Vite has no functional disadvantage for this use case.

---

## ADR-003: Zustand vs. Redux for Frontend State

**Status:** Decided — Zustand

**Context:**

The frontend needs to manage circuit definition, simulation results, agent conversation state, and UI state. All are event-driven by WebSocket push events from the backend.

**Decision:**

Zustand is chosen because:
- Minimal boilerplate; slices map cleanly to domain concerns
- Works well with TypeScript
- WebSocket events can directly call store actions without action dispatchers
- Redux's ceremony (reducers, action creators, dispatch) is not justified for this application's size

Both are free; Zustand fits better for a WebSocket event-driven state model.

---

## ADR-004: Qiskit vs. Alternative Quantum Simulation Libraries

**Status:** Decided — Qiskit + Qiskit Aer

**Context:**

The quantum simulation engine must accurately compute statevectors, partial traces, reduced density matrices, and measurement probabilities for circuits up to ~10 qubits.

**Evaluated alternatives:**
- **PennyLane:** Primarily designed for quantum machine learning; differentiable programming adds unnecessary complexity
- **Cirq:** Google-focused; less community tooling for general circuit simulation
- **QuTiP:** Open quantum systems library; designed for density matrix evolution under Lindblad dynamics, not gate-based circuits
- **Custom NumPy:** Would require implementing all gate matrices, tensor products, partial trace, and density matrix operations from scratch — high risk of numerical errors

**Decision:**

Qiskit 1.x + Qiskit Aer is chosen. All are free, open-source, and require no API keys. `AerSimulator` with `method='statevector'` is the fastest local statevector simulator available in Python. `qiskit.quantum_info.partial_trace` and `DensityMatrix` classes handle reduced states correctly.

---

## ADR-005: LangGraph vs. Direct LLM API for Agent

**Status:** Decided — LangGraph

**Context:**

The agent must:
1. Assemble circuit context before reasoning
2. Call multiple tools in sequence (e.g., inspect → add gate → simulate → explain)
3. Branch on tool results (e.g., retry on version conflict)
4. Pause for user confirmation before destructive actions
5. Synthesize a final natural-language response after all tool calls

A direct LLM API call cannot implement items 1, 3, 4, or 5 without additional orchestration code.

**Decision:**

LangGraph is chosen because it provides:
- A stateful graph model for the agent execution flow
- Explicit nodes for context assembly, reasoning, tool execution, validation, and response synthesis
- Conditional branching based on tool results
- Native support for human-in-the-loop (pause/resume for confirmations)
- Provider-independent via LangChain's `BaseChatModel`
- Free and open-source (MIT)

---

## ADR-006: Ollama as Default LLM Provider

**Status:** Decided — Ollama is the default

**Context:**

The project requires a zero-purchase implementation. Using OpenAI GPT-4o or any paid provider as the default would violate this constraint because:
- Users would need to purchase API credits before they can use the agent
- There is no free OpenAI tier for API access beyond trials
- Users should be able to run the full platform immediately after cloning the repository

**Evaluated options:**

| Option | Zero-cost? | Local? | Tool-calling? |
|--------|-----------|-------|--------------|
| Ollama | Yes | Yes | Yes (with capable models) |
| OpenAI | No | No | Excellent |
| Groq | Free tier with limits | No | Good |
| Gemini | Free tier with limits | No | Good |
| watsonx | Varies | No | Good |

**Decision:**

Ollama is the default LLM runtime. It runs locally with no API key and no cost after the initial free model download.

**Recommended default model:** `llama3.2` (fast, good tool-calling quality). `qwen2.5` is recommended as an alternative for circuits requiring more complex reasoning.

**Important caveat:** Local models are smaller than cloud models and have shorter context windows (typically 4K–8K tokens versus 128K+ for GPT-4o). The agent context assembler must produce compact summaries to stay within limits. This is a design constraint that is addressed in `context.py` and in the context window management section of `AGENT_SPECIFICATION.md`.

**Switching to a cloud provider:** A single configuration change (`LLM_PROVIDER=openai`, `OPENAI_API_KEY=...`) is sufficient. No code changes required. This can be done through the Settings UI.

---

## ADR-007: Provider-Independent LLM Integration

**Status:** Decided — LangChain provider abstractions

**Context:**

The user has access to OpenAI, Google Gemini, Groq, IBM watsonx, and Ollama. The architecture must support all of them without coupling the agent logic to any single provider.

**Decision:**

LangChain's provider-specific wrappers (`ChatOllama`, `ChatOpenAI`, `ChatGoogleGenerativeAI`, `ChatGroq`) all implement `BaseChatModel`. A `ProviderFactory` in `providers.py` reads the `LLM_PROVIDER` environment variable and returns the appropriate model instance. The LangGraph agent graph receives a `BaseChatModel` and is completely provider-agnostic.

**Tool-calling compatibility:** All major providers support tool/function calling through LangChain's unified `.bind_tools()` interface. Provider-specific differences in tool schemas are abstracted by LangChain.

---

## ADR-008: SQLite vs. PostgreSQL for Persistence

**Status:** Decided — SQLite from Phase 1; PostgreSQL as optional migration in Phase 6

**Context:**

Circuit state must persist across backend restarts from Phase 1. The original plan deferred all persistence to Phase 6, which was rejected in the final requirements.

**Evaluated options:**
- **In-memory only:** Rejected — state lost on restart
- **SQLite:** Embedded, zero infrastructure, free, adequate for single-user local development
- **PostgreSQL:** Requires a running database server; overkill for single-user Phase 1–5

**Decision:**

SQLite is used from Phase 1. It is embedded in Python's standard library, requires no installation, and stores data in a single file.

**Migration safety:** The repository layer (`repositories.py`) abstracts all SQL. Migrating to PostgreSQL in Phase 6 requires changing `DATABASE_URL` and running `alembic upgrade head`. No business logic changes.

**SQLite limitations to be aware of:**
- Not suitable for concurrent writes from multiple server processes
- JSON column support varies slightly between SQLite versions; SQLAlchemy handles this transparently
- These limitations are not relevant for Phase 1–5 single-user local deployment

---

## ADR-009: Modular Monolith vs. Microservices

**Status:** Decided — Modular Monolith

**Context:**

The system has three clearly separable functional domains: circuit management, simulation, and agent. These could be deployed as separate microservices.

**Decision:**

A single FastAPI application with well-structured internal modules is chosen because:
- The circuit mutation service, simulation engine, and agent tools are tightly coupled within a single request flow
- Microservices would introduce inter-service latency, service discovery, and distributed tracing overhead with no benefit for a single-team project
- The application deploys as a single Docker container
- If scale requirements change, the internal module boundaries make extraction into separate services straightforward

---

## ADR-010: WebSocket vs. Polling for State Synchronization

**Status:** Decided — WebSocket

**Context:**

Circuit mutations triggered by the agent must immediately update all UI panels (circuit editor, Bloch spheres, state inspector). This requires push notification from the backend.

**Evaluated alternatives:**
- **Short polling:** Unnecessary server load; latency proportional to interval
- **Long polling:** More efficient but adds HTTP overhead
- **Server-Sent Events (SSE):** Unidirectional; no bidirectional protocol for confirmations
- **WebSocket:** Full-duplex; enables both push events and bidirectional protocol

**Decision:**

FastAPI's native WebSocket support is used. Each session maintains one WebSocket connection. The backend broadcasts events to the session's WebSocket on every state mutation.

---

## ADR-011: Bloch Sphere — Reduced Density Matrix vs. Pure State

**Status:** Decided — Reduced Density Matrix always

**Context:**

For entangled multi-qubit systems, individual qubits do not have pure states. Treating them as pure states and computing Bloch vectors from `alpha`, `beta` amplitudes is mathematically incorrect.

**Decision:**

Bloch vectors are always computed from reduced density matrices:
1. Compute the full statevector via Qiskit Aer
2. Compute the reduced density matrix for qubit `k` using `qiskit.quantum_info.partial_trace`
3. Extract the Bloch vector: `r_x = 2·Re(ρ₀₁)`, `r_y = 2·Im(ρ₀₁)`, `r_z = ρ₀₀ − ρ₁₁`
4. For pure states, `|r| = 1`. For mixed states (entangled qubits), `|r| < 1`.

The Bloch sphere visualization renders the state arrow with length proportional to the Bloch vector magnitude. For maximally mixed states (Bell state qubits), a visual indicator shows "Mixed State (Entangled)" alongside the zero-length arrow.

The existing `index 1.html` visualization assumes `|r| = 1` always. This assumption is removed in the new architecture.

---

## ADR-012: Auto-Simulation Threshold

**Status:** Decided — 5 qubits, configurable

**Context:**

Should the circuit re-simulate automatically after every gate change, or only when the user explicitly clicks Run?

**Trade-offs:**
- Auto-simulation: immediate feedback; risk of excessive simulation calls for large circuits
- Manual run: explicit control; risk of user forgetting to simulate; stale Bloch spheres

**Decision:**

- For circuits with ≤ 5 qubits: auto-simulate after every gate change (debounced by 500 ms), **only if the circuit is structurally valid**
- For circuits with > 5 qubits: mark simulation as stale; require explicit Run button click
- Invalid circuits never auto-simulate; validation feedback is shown instead

The threshold value (`auto_simulate_threshold`, default: 5) is configurable in application settings and through the Settings API endpoint. This allows users to adjust based on their hardware performance.

---

## ADR-013: React Three Fiber vs. Vanilla Three.js

**Status:** Decided — Vanilla Three.js with React hooks

**Context:**

The existing Bloch sphere implementation uses vanilla Three.js. React Three Fiber (R3F) is a React-idiomatic alternative.

**Decision:**

Vanilla Three.js with `useEffect`/`useRef` hooks is used because:
- The existing implementation is already in vanilla Three.js and is well-tested
- Migrating to R3F would require rewriting the entire scene, geometry, animation loop, and OrbitControls setup
- The `BlochSphereRenderer` component has stable, predictable props (a `BlochVector` and animation settings) that do not require the declarative scene model of R3F
- The rewrite cost is not justified by any functional improvement

The Three.js version is updated from r128 (CDN) to the latest npm package for ES module support and bug fixes.

---

## ADR-014: pgvector and Documentation Retrieval

**Status:** Deferred — Not in scope for Phase 1–5

**Context:**

The agent could optionally retrieve quantum computing documentation (Qiskit docs, gate descriptions, algorithm references) using vector similarity search. This would require a vector database like pgvector or Chroma.

**Decision:**

pgvector and documentation retrieval are deferred to Phase 5–6 at earliest. Reasons:
1. The agent already has access to the full live application state through its tool set, which is sufficient for the core use cases
2. The agent can explain gates and circuits using its own parametric knowledge, supplemented by structured simulation data
3. Adding vector retrieval increases infrastructure complexity without clear benefit for Phases 1–4
4. pgvector requires PostgreSQL, which is itself deferred to Phase 6

If vector retrieval is introduced, Chroma (free, runs locally, no server required) is preferred over pgvector for the same zero-purchase reasons that drove the SQLite decision.

---

## ADR-015: Circuit JSON — Full Snapshots vs. Diffs in History

**Status:** Decided — Full snapshots

**Context:**

The `circuit_history` table needs to store circuit states for undo/redo. Options are:
1. **Full snapshots:** Store complete circuit JSON before and after each mutation
2. **Diffs:** Store only the changed parts (e.g., a JSON patch)

**Decision:**

Full snapshots are stored. Reasons:
- Undo/redo is instant: load the before_json from history, no patch application logic required
- For typical circuits (< 50 gates), snapshot size is < 10 KB — negligible in SQLite
- Diff-based approaches require implementing JSON patch logic and handling edge cases
- The simplicity benefit of full snapshots is worth the marginal storage increase

---

## ADR-016: Deployment Target

**Status:** Decided — Local docker-compose as primary; free-tier cloud as optional

**Context:**

The zero-purchase constraint requires a deployment path that does not mandate paid hosting.

**Decision:**

The primary deployment target is **local development via docker-compose**. This is always free and always available.

For cloud deployment, free tiers of Render, Railway, or Fly.io are evaluated in Phase 6. Specific constraints to verify:
- **Render free tier:** Services sleep after inactivity; has RAM and CPU limits. Qiskit Aer may exceed free tier RAM. Evaluate before committing.
- **Railway free tier:** Has monthly usage credits; evaluate whether simulation workloads fit within them.
- **Fly.io free tier:** Limited compute; suitable for the FastAPI backend but may require paid plan for Qiskit Aer.

**Kubernetes:** Not introduced. No genuine technical requirement exists. docker-compose is sufficient.

---

## ADR-017: LLM Provider Strategy — Server-Side Gateway with Groq as Primary

**Status:** Decided — Server-side LLM Gateway; Groq (free tier) as primary production provider

**Date:** 2026-12-02

**Context:**

QubitLab is intended to be a publicly accessible web application. Users must be able to open the application and immediately use the AI assistant without installing any local software, configuring API keys, or selecting a provider. The original ADR-006 decision (Ollama as default) was correct for local development but is incompatible with a hosted public application where users cannot be required to install Ollama.

**Decision:**

Implement a **Server-side LLM Gateway** (`app/core/agent/providers.py` + `app/core/agent/gateway.py`) that:
1. Abstracts the LLM provider behind a `BaseChatModel` interface
2. Keeps all API keys exclusively in server environment variables
3. Selects the active provider via `LLM_PROVIDER` environment variable
4. Never exposes credentials to the frontend

**Provider hierarchy for production:**
1. **Groq** (primary) — `qwen/qwen3.8-27b` model; 131K context; tool calling; free tier 1K RPD / 200K TPD
2. **IBM watsonx.ai** (secondary fallback) — activated only when credentials are configured
3. **Ollama** — development environment only; never deployed to production

**Groq free tier limitations acknowledged:**
- 1,000 requests/day and 200,000 tokens/day globally across all users
- Approximately 100 agent interactions/day at typical token usage
- Not sufficient for unlimited public usage
- Requires a paid plan or explicit capacity planning for production launch

**Mitigation:** Per-user rate limiting (10 requests/hour default) and global daily budget enforcement in the gateway. Graceful degradation message when quota is exhausted. Deterministic features (circuit editor, Qiskit simulation) always work regardless of AI availability.

**Data handling:** Groq does not retain inference data by default; ZDR is available. Circuit data included in AI prompts is subject to the user's acceptance of Groq's terms of service.

**Alternatives considered:**

| Alternative | Reason Rejected |
|-------------|----------------|
| Ollama (local, default) | Requires users to install local software — incompatible with hosted public application |
| OpenAI GPT-4o | Paid API with no free tier; violates zero-purchase constraint |
| Google Gemini (free tier) | Current API terms impose restrictions relevant to applications likely accessed by under-18 users; unpaid-tier data handling concerns |
| Self-hosted Llama via HuggingFace Inference | Complex infrastructure; exceeds hosting constraints for Render free tier |
| OpenRouter | Optional adapter only; free model availability and terms change frequently |

---

## ADR-018: LangGraph Version — Stable 1.x

**Status:** Decided — LangGraph 1.2.25 with langgraph-checkpoint-sqlite 3.1.3

**Date:** 2026-12-02

**Context:**

LangGraph has undergone significant API evolution. The original TECH_STACK.md referenced `0.1+`. LangGraph 1.x (now at 1.2.25 as of 2026-12-02) introduces a stable `StateGraph` API, improved `SqliteSaver` checkpointing, and native support for human-in-the-loop via `interrupt()` and `Command`. These features are required for Phase 4 (read-only tools) and Phase 5 (write tools with human approval).

**Decision:**

Pin `langgraph==1.2.25` and `langgraph-checkpoint-sqlite==3.1.3`.

Key 1.x patterns used:
- `StateGraph` with `TypedDict` state annotation
- `@tool` from `langchain_core.tools` for tool definitions
- `create_react_agent` for simple read-only Phase 4 agent
- `SqliteSaver.from_conn_string()` for workflow checkpointing
- `interrupt()` for Phase 5 human approval checkpoints
- `recursion_limit=10` to prevent infinite tool loops

**Compatibility:** Python 3.10+ required for `langgraph-checkpoint-sqlite` 3.x. Project runs Python 3.14.5. ✅ Compatible.

**Dependency chain:**
- `langgraph-checkpoint-sqlite==3.1.3` requires `langgraph-checkpoint<5.0.0,>=4.3.1` and `sqlite-vec>=0.1.6` and `aiosqlite>=0.20`
- These are transitive dependencies managed by pip; no manual installation needed beyond pinning `langgraph-checkpoint-sqlite==3.1.3`

---

## ADR-019: Hybrid Agent Memory Architecture

**Status:** Decided — Three separated memory layers

**Date:** 2026-12-02

**Context:**

An AI agent that operates on quantum circuits needs three distinct types of memory:
1. What the user has said (conversation history)
2. What the circuit currently looks like (live circuit state)
3. What the agent was doing in a multi-step workflow (execution state)

Conflating these leads to agents that act on stale circuit state, repeat already-performed actions, or lose context after browser reloads.

**Decision:**

Three clearly separated memory layers:

| Layer | Responsibility | Implementation | Source of Truth |
|-------|--------------|----------------|----------------|
| A: Conversation | User messages, agent responses | `conversation_messages` SQLite table | SQLite |
| B: Circuit Context | Current circuit + simulation state | Canonical `circuits` + `simulation_results` tables | SQLite (always fresh) |
| C: Execution | LangGraph workflow state | LangGraph SqliteSaver checkpointer | SQLite (checkpointer) |

**Critical rule:** Layer B (circuit state) always overrides Layer A (conversation). The agent must retrieve the current circuit from the database immediately before any action, never from conversation history.

**Thread identity:** `circuit_{circuit_id}` — ties conversation and checkpoint state to a specific circuit. This allows different circuits to have independent conversation histories while sharing the same SQLite database.

**Alternatives considered:**

| Alternative | Reason Rejected |
|-------------|----------------|
| Redis for checkpoint state | Unnecessary external dependency; SQLite is sufficient for single-process deployment |
| In-memory conversation history only | History lost on page reload; poor UX |
| Store full circuit JSON in conversation history | Too large; becomes stale; duplicates the canonical source |
| Separate SQLite files for checkpoint and conversation | Unnecessary complexity; LangGraph manages its own tables cleanly |

---

## ADR-020: Groq Model Selection — qwen/qwen3.8-27b

**Status:** Decided (preliminary) — verify during Phase 4 testing

**Date:** 2026-12-02

**Context:**

Groq's free tier (as of 2026-12-02) no longer offers free access to Llama 3.3 70B or Llama 3.1 8B — these now require "Contact Sales" (Enterprise). The available free-tier models with tool calling are `openai/gpt-oss-20b` and `qwen/qwen3.8-27b`.

**Decision:**

Default to `qwen/qwen3.8-27b` as the production model:
- 131K context window (supports full circuit context)
- 450 t/s (sub-second for typical agent responses)
- Strong tool-calling reliability
- Free tier: 200K TPD, 1K RPD (same as other free models)
- Cost on paid plan: $0.80/$4.00 per 1M tokens input/output

`openai/gpt-oss-20b` is the alternative:
- 1,000 t/s (fastest on Groq)
- Lower cost: $0.17/$0.36 per 1M tokens
- 131K context window

**Recommendation:** Test both models during Phase 4 Sub-Task 4-I (agent evaluation). The default can be changed via `LLM_MODEL` environment variable without code changes.

**Note on Llama models:** Llama 3.1 8B and 3.3 70B were listed as production models but require an Enterprise plan. Do not assume free-tier access to these models. Always verify model availability at [console.groq.com/docs/models](https://console.groq.com/docs/models) before committing to a specific model ID.

---

## ADR-021: Proposal-Staged Write Tools vs Synchronous Graph Checkpoints

**Status:** Implemented (Phase 5)

**Context:** Human approval for circuit mutations must remain atomic, crash-safe across HTTP requests or worker threads, immune to stale circuit edits while a user reviews a proposal, and safe against duplicate replay clicks or network retries.

**Decision:** Keep LangGraph execution finite per HTTP turn (`run_agent_turn`) while write tools mutate an isolated `ProposalStagingContext` copy rather than `circuits`. Persist the validated proposal, target circuit snapshot, semantic diff, and consequences in `agent_approval_requests`, and execute only on an explicit `POST /api/v1/agent/approvals/{approval_id}/approve` transition (`pending -> executing -> approved`) that verifies session ownership and `circuit.version == base_version`.

**Consequences:** Zero long-lived suspended Python threads across HTTP turns; trivial duplicate-replay protection via SQL conditional `UPDATE`; clear `409 Conflict` feedback when the circuit advances concurrently.

---

## ADR-022: Thread-Safe WebSocket + SQLite Activity Stream & Session Scoping

**Status:** Implemented (Phase 5)

**Context:** LangGraph turns execute in worker threads via `anyio.to_thread.run_sync`, while browser WebSocket connections live on FastAPI's asyncio event loop. Additionally, legacy Phase 1–4 integration tests create circuits without session headers while authenticated UI sessions require strict tenant/session isolation.

**Decision:**
1. Persist every `AgentActivityEvent` synchronously to SQLite (`agent_activity_events`) so REST recovery on reconnect never loses events, and bridge live pushes to connected WebSockets via `ConnectionManager.emit_from_thread` (`asyncio.run_coroutine_threadsafe`).
2. Scope `projects` and `circuits` with nullable `owner_session_id`: bind ownership when an explicit `X-Session-ID` header or `qubitlab_session_id` cookie is presented (bootstrapped automatically by the frontend via `POST /api/v1/settings/session`), and enforce strict `403` / WebSocket `1008` checks whenever an owned circuit, project, approval, or execution trace is accessed.

---

## ADR-023: Authoritative Export Normalization with Explicit Limitation Warnings

**Status:** Implemented (Phase 5)

**Decision:** Translate circuits through Qiskit (`qiskit.qasm2.dumps`, `qiskit.qasm3.dumps`, `qc.draw(output="text")`) rather than fragile custom string templates. When canonical QubitLab features cannot be represented natively (e.g., non-`|0>` qubit initial states in OpenQASM or gates ordered after mid-circuit measurements), prepend explicit unitary state-preparation gates and attach clear warnings instead of silently dropping circuit semantics.

---

## ADR-024: Single-Container Render Deployment vs Multi-Service Split

**Status:** Implemented (Phase 6)

**Decision:** Build a root multi-stage [`Dockerfile`](Dockerfile) (`node:20-alpine` SPA build + `python:3.12-slim` FastAPI runtime with `FRONTEND_DIST_DIR=/app/frontend/dist`) for Render Blueprint deployment (`render.yaml`), while keeping `docker-compose.yml` (`frontend` Nginx with WebSocket Upgrade headers + `backend`) for local multi-container workflows.

**Consequences:** Avoids dual-service CORS complexity and fits cleanly within a single Render Free or Starter service. Free tier SQLite remains ephemeral on container sleep/redeploy; Starter Persistent Disk (`/var/data`) or external PostgreSQL is documented for durable persistence.

---

## ADR-025: Server-Side Session Ledger, Strict CSP & ASGI Middleware Guard

**Status:** Implemented (Phase 6)

**Decision:** Enforce security headers (`CSP` without inline script exceptions, `X-Frame-Options: DENY`, `nosniff`, `HSTS` in prod), `1 MB` payload limits, per-IP route rate limits, and `X-Request-ID` correlation in an ASGI middleware (`app/api/middleware/security.py`), paired with a database-backed `user_sessions` table supporting server-side revocation (`POST /settings/session/revoke`) and TTL expiry.

**Consequences:** WebSocket frames stream without HTTP body buffering overhead while HTTP/WS endpoints reject revoked or expired sessions with `401` / `1008`.

---

## ADR-026: Bounded Simulation Guard & Vectorized Partial Trace ($O(4^N) \to O(2^N)$)

**Status:** Implemented (Phase 6)

**Decision:** Enforce explicit limits (`MAX_CIRCUIT_QUBITS=12`, `MAX_CIRCUIT_GATES=500`, `MAX_SIMULATION_MEMORY_MB=64`, `MAX_SIMULATION_SHOTS=20000`, `MAX_CONCURRENT_SIMULATIONS=4`, `SIMULATION_TIMEOUT_SECONDS=15.0`), replace $O(4^N)$ Python loops in `partial_trace_qubit()` (`bloch.py`) with $O(2^N)$ NumPy BLAS matrix multiplication, and replace exponential `initialize()` state synthesis in `measure_circuit()` with $O(N)$ product-state gates.

**Consequences:** Protects 512 MB containers from OOM/DoS while speeding 12-qubit simulation from >90s timeouts to ~35 ms.

---

## ADR-027: In-Process `structlog` & `psutil` Observability Over External APM

**Status:** Implemented (Phase 6)

**Decision:** Emit JSON `structlog` events correlated by `request_id` to container stdout and expose `/health/live`, `/health/ready`, and `GET /api/v1/metrics` (`psutil` + counters) instead of adding paid proprietary APM SDKs or separate metrics servers.

**Consequences:** Zero licensing cost and minimal memory overhead (~100 MB total RSS at 12 qubits).
