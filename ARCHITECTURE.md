# QubitLab — Architecture Document

> **Status:** Implemented (Phases 1–6 Complete — Production-Hardened & Deployment-Ready)  
> **Version:** 3.0 (Phase 6 Production Architecture Sync)  
> **Date:** 2026-12-02

---

## A. Product Definition

### Product Vision

QubitLab is an AI-powered, agentic quantum computing playground. It enables users to design, simulate, visualize, and understand quantum circuits through a unified professional workspace. The core differentiator is a context-aware AI agent that understands the entire live circuit state and can create, modify, debug, and explain circuits through natural-language interaction.

The entire platform is implementable using free and open-source technologies. No paid API keys, subscriptions, or cloud services are required to operate core functionality. External LLM providers are optional integrations using user-supplied keys.

### Core Use Cases

| ID | Use Case |
|----|----------|
| UC-01 | Create a quantum circuit using a visual drag-and-drop editor |
| UC-02 | Generate a quantum circuit from a natural-language prompt |
| UC-03 | Execute a quantum circuit and inspect the resulting quantum state |
| UC-04 | Visualize single-qubit states on interactive 3D Bloch spheres |
| UC-05 | Inspect full multi-qubit state vectors, amplitudes, and probabilities |
| UC-06 | Ask the AI agent questions about the current circuit and simulation results |
| UC-07 | Instruct the AI agent to modify the circuit through natural language |
| UC-08 | Debug invalid or unintended gate configurations with agent assistance |
| UC-09 | Understand the mathematical effect of every gate operation |
| UC-10 | Maintain continuous synchronization across all UI modules |
| UC-11 | Save, load, and manage multiple circuit projects persistently |
| UC-12 | Select and configure the LLM provider and model through application settings |

### Functional Requirements

- Multi-qubit visual circuit editor with drag-and-drop gate placement
- Complete quantum simulation using Qiskit + Qiskit Aer (statevector simulator)
- Accurate Bloch sphere visualization derived from reduced density matrices
- Full quantum state inspector: amplitudes, probabilities, density matrix
- Agentic AI assistant with tool-calling capabilities via LangGraph
- Natural-language circuit creation and modification
- Circuit versioning, undo/redo, and history
- Real-time state synchronization between all modules via WebSocket
- Circuit validation at frontend, backend schema, and quantum levels
- Secure, provider-independent server-side LLM Gateway (`groq` production primary, optional `watsonx`/`openrouter` fallbacks; `ollama` local dev-only)
- Project persistence from Phase 1 using SQLite
- Configurable LLM provider and model selection in application settings
- Auto-simulation for circuits ≤ 5 qubits; manual Run for larger circuits

### Non-Functional Requirements

- **Zero-cost operation:** All core functionality works without paid APIs or services
- **Mathematical correctness:** All quantum calculations performed by Qiskit, never by LLM
- **Reproducibility:** Given the same circuit, the simulation must always produce the same result
- **Type safety:** TypeScript on the frontend, Pydantic on the backend
- **Modularity:** Each module independently testable and replaceable
- **Security:** API keys never exposed to the frontend; prompt injection mitigated
- **Performance:** Circuit execution < 2 seconds for circuits up to 10 qubits
- **Maintainability:** Clean separation of concerns; well-documented interfaces
- **Responsiveness:** UI usable on screens ≥ 1024px wide
- **Persistence:** Circuit state must survive backend restarts from Phase 1

### Explicitly Out-of-Scope Features

- Learning management system, courses, lessons, or certificates
- Student dashboards or learning paths
- Multi-user collaboration (Phase 1–5)
- Cloud quantum backend execution (IBM Quantum, AWS Braket) — evaluatable in a later phase
- Circuit export to QASM or OpenQASM 3 as a primary feature (secondary/later)
- Mobile-first design (desktop workspace first)
- Real-time multi-user co-editing
- pgvector or vector database for documentation retrieval (deferred to Phase 5–6 if justified)
- Paid cloud services of any kind as mandatory dependencies

---

## B. Existing Application Assessment

### Existing Code Analysis

The existing [`index 1.html`](index%201.html) is a self-contained single-file application combining HTML, CSS, and JavaScript. It uses Three.js r128 and OrbitControls loaded from CDNs.

**What it implements:**

- A 3D Bloch sphere rendered with `THREE.SphereGeometry`, wireframe overlay, and three equatorial rings
- A yellow state vector arrow (`THREE.ArrowHelper`) that rotates around a chosen axis
- A rotation trajectory trail using `THREE.BufferGeometry` with a rolling `Float32Array`
- A dashed rotation-axis line displayed during animation
- Axis labels (|0⟩, |1⟩, |+⟩, |−⟩, |+i⟩, |−i⟩) as canvas-texture sprites
- Six axis arrows (±X, ±Y, ±Z) with color coding
- A coordinate system conversion: `qToThree` (quantum XYZ → Three.js XZY) and `threeToQ`
- Telemetry: Bloch vector (x,y,z), polar angle θ, azimuthal angle φ, named state label
- Gate library as a plain JavaScript object (`GATES`) mapping gate names to rotation axis and angle
- UI panel with gate dropdown, rotation angle slider (−360° to +360°, step 15°), apply button, reset button
- A single animation loop using `requestAnimationFrame` with cubic ease-in-out interpolation
- Responsive CSS with mobile breakpoint

**Gate definitions present:**

| Gate | Axis | Angle |
|------|------|-------|
| X | (1,0,0) | π |
| Y | (0,1,0) | π |
| Z | (0,0,1) | π |
| H | (1,0,1) | π |
| S | (0,0,1) | π/2 |
| S† | (0,0,1) | −π/2 |
| T | (0,0,1) | π/4 |
| T† | (0,0,1) | −π/4 |
| √X | (1,0,0) | π/2 |
| √X† | (1,0,0) | −π/2 |
| Rx(θ) | (1,0,0) | slider |
| Ry(θ) | (0,1,0) | slider |
| Rz(θ) | (0,0,1) | slider |

### Reusable Components

| Component | Reuse Strategy |
|-----------|---------------|
| Three.js Bloch sphere geometry (sphere, wireframe, rings, axis arrows, labels) | Extract into a React component (`BlochSphereRenderer.tsx`); upgrade Three.js to npm package |
| OrbitControls setup and camera configuration | Carry forward with updates |
| Coordinate mapping (`qToThree`, `threeToQ`) | Extract into a pure utility module (`blochCoordinates.ts`) |
| Rotation animation (axis-angle rotation with cubic ease) | Carry forward as an animation hook |
| Rotation trail (BufferGeometry trail) | Carry forward |
| Rotation-axis dashed line | Carry forward |
| State label recognition (named states near poles/axes) | Carry forward as a utility function (`stateLabels.ts`) |
| Polar/azimuthal angle computation | Carry forward |
| Design language (dark slate palette, `#38bdf8` accent, Consolas telemetry) | Carry forward as Tailwind theme |

### Refactoring Requirements

| Item | Required Change |
|------|----------------|
| Single-file monolith | Decompose into React component tree |
| Global mutable state (`currentThreeVec`, `isAnimating`, etc.) | Move to Zustand store |
| CDN Three.js import | Replace with npm package; use ES modules |
| Gate `GATES` object for Bloch visualization | Decouple from simulation; Bloch sphere receives Bloch vector from backend |
| UI panel → gate library | Replace with structured gate palette in left panel |
| `updateTelemetry()` direct DOM manipulation | Replace with reactive state → component props |
| Hard-coded single qubit | Extend to multi-qubit with per-qubit Bloch sphere |
| Animation loop in global scope | Encapsulate in `useEffect` / `useRef` within React component |

### Technical Limitations of Existing Implementation

1. **No complex amplitude state vector.** The existing code represents the qubit as a 3D Bloch vector. It has no `alpha`, `beta` complex amplitudes. It cannot represent the full quantum state.
2. **No multi-qubit support.** The design is strictly single-qubit. There is no concept of a register, entanglement, or controlled gates.
3. **No simulation engine.** Gate operations are geometrically correct Bloch rotations but are not derived from quantum gate matrix multiplication.
4. **No measurement.** There is no measurement operation or probabilistic collapse.
5. **No circuit model.** There is no concept of a gate sequence, circuit, or execution history.
6. **Global mutable state** makes the code difficult to extend, test, or synchronize.
7. **Mixed states not supported.** For entangled multi-qubit systems, individual qubit states become mixed. The existing code cannot represent mixed states.

### Migration Strategy

The migration strategy is **extract and embed**:

1. Extract the Three.js visualization into a React component (`BlochSphereRenderer.tsx`) that accepts a Bloch vector `{x, y, z}` as props.
2. Replace all internal quantum state computation with data flowing from the Qiskit simulation backend.
3. Bloch coordinates are computed from reduced density matrices on the backend and passed to the visualization component.
4. The existing gate `GATES` object is replaced by a gate catalog used only for display purposes in the circuit editor; actual gate operations are executed by Qiskit.
5. All design tokens (colors, fonts, spacing) are preserved and codified in a Tailwind theme.

---

## C. System Architecture

### High-Level Architecture

QubitLab is designed as a **modular monolith** with a clear frontend/backend split. The system has four primary layers:

1. **Frontend** — React/TypeScript SPA delivering the workspace UI
2. **Backend** — Python/FastAPI service owning the circuit definition, simulation engine, and agent
3. **Simulation Engine** — Qiskit + Qiskit Aer, invoked within the backend process
4. **LLM** — Ollama (local, zero-cost, default) or optional external providers via user-supplied keys

There is **one canonical state** per workspace session, owned by the backend. The frontend is a view/controller over that state. Circuit state is persisted to SQLite from Phase 1 so restarts never cause data loss.

### Zero-Cost Operation Model

The default configuration requires no external paid services:

| Concern | Zero-Cost Solution |
|---------|-------------------|
| LLM inference | Ollama running locally (no API key, no cost) |
| Quantum simulation | Qiskit Aer running locally (open-source) |
| Database | SQLite embedded in the backend process |
| Frontend build | Vite + npm (open-source) |
| Deployment | Local development or any free-tier host |

External LLM providers (OpenAI, Groq, Gemini, watsonx) are **optional** integrations that require user-supplied API keys. Their costs, usage limits, and terms of service are entirely the responsibility of the user and their chosen provider.

### Component Architecture

```
QubitLab Frontend (React/TypeScript)
├── TopNav (Save, Undo, Redo, Run, Reset, Settings)
├── LeftPanel
│   ├── GateLibrary (gate palette, drag sources)
│   ├── QubitManager (add/remove qubits, name qubits)
│   └── CircuitComponents (circuit templates)
├── CentralPanel
│   └── CircuitEditor (React Flow with custom nodes/edges)
│       ├── QubitWires (horizontal quantum wires)
│       ├── GateNodes (draggable, column-snapping)
│       ├── ControlEdges (CNOT, CZ control lines)
│       ├── MeasurementNodes
│       └── ExecutionStepIndicator
├── RightPanel
│   ├── BlochSpherePanel
│   │   ├── QubitSelector
│   │   └── BlochSphereRenderer (Three.js, extracted)
│   ├── StateInspector
│   │   ├── StateVectorTable
│   │   ├── AmplitudesPanel
│   │   ├── ProbabilityBar
│   │   └── DensityMatrixPanel
│   └── MeasurementPanel
└── BottomPanel (expandable)
    └── AgentChat
        ├── MessageList
        ├── ToolActivityLog
        ├── CircuitModificationSummary
        ├── ValidationMessages
        └── ChatInput
```

### Backend Architecture

```
QubitLab Backend (FastAPI)
├── api/
│   ├── routers/
│   │   ├── circuit.py      (CRUD circuit operations)
│   │   ├── simulation.py   (run, step, reset)
│   │   ├── agent.py        (agent chat, confirm, history)
│   │   ├── settings.py     (LLM provider config, app settings)
│   │   └── ws.py           (WebSocket hub)
│   └── middleware/
│       ├── auth.py
│       └── validation.py
├── core/
│   ├── circuit/
│   │   ├── models.py       (Pydantic circuit schema)
│   │   ├── mutations.py    (validated circuit mutation service)
│   │   ├── validator.py    (circuit validation engine)
│   │   └── versioning.py   (version tracking, conflict detection)
│   ├── simulation/
│   │   ├── engine.py       (Qiskit + Aer wrapper)
│   │   ├── bloch.py        (reduced density matrix → Bloch vector)
│   │   └── results.py      (simulation result schema + serialization)
│   ├── agent/
│   │   ├── graph.py        (LangGraph agent definition)
│   │   ├── tools.py        (all agent tools)
│   │   ├── context.py      (agent context assembly)
│   │   ├── providers.py    (LLM provider abstraction: Ollama default, others optional)
│   │   └── memory.py       (conversation memory)
│   └── state/
│       ├── store.py        (in-memory canonical state per session)
│       └── events.py       (event model, WebSocket broadcast)
├── db/
│   ├── database.py         (SQLite connection + SQLAlchemy setup)
│   ├── models.py           (ORM models: projects, circuits, history, sessions)
│   ├── repositories.py     (data access layer — DB-agnostic interface)
│   └── migrations/         (Alembic migration scripts)
├── config.py               (environment-based configuration)
└── main.py                 (FastAPI app entry point)
```

The `repositories.py` layer abstracts all SQL operations behind a clean interface. This is the **migration seam** that allows swapping SQLite for PostgreSQL without touching business logic.

### Frontend Architecture

The frontend is built with React 18 + TypeScript + Vite. State management uses **Zustand** for the canonical client-side state mirror, with WebSocket events pushing updates from the backend.

Key architectural decisions:
- **React Flow** is used for the circuit editor with custom `GateNode`, `ControlEdge`, and `MeasurementNode` types. Qubit wires are horizontal; gate nodes snap to integer column positions (see ARCHITECTURAL_DECISIONS.md for full analysis).
- **Three.js** is integrated via `useEffect`/`useRef` hooks in a dedicated `BlochSphereRenderer` component (extracted from `index 1.html`).
- The Zustand store is the single source of truth on the frontend, always reflecting the backend canonical state.
- WebSocket events update the Zustand store; components are reactive to store changes.
- A **Settings panel** allows users to select their LLM provider and enter optional API keys; keys are sent securely to the backend and never stored in localStorage or transmitted in URLs.

### Quantum Simulation Architecture

The simulation engine wraps Qiskit and Qiskit Aer:

1. **Circuit Definition Layer:** A Qiskit `QuantumCircuit` is constructed from the canonical circuit JSON.
2. **Validation Gate:** Circuit is validated before execution; invalid circuits return errors, not simulation results.
3. **Execution Layer:** `AerSimulator` runs `statevector` simulation.
4. **State Extraction Layer:** The statevector is extracted and post-processed:
   - Amplitude array (complex numbers)
   - Probability distribution
   - Reduced density matrices per qubit (via `qiskit.quantum_info.partial_trace`)
   - Bloch vectors from: `r_x = 2·Re(ρ₀₁)`, `r_y = 2·Im(ρ₀₁)`, `r_z = ρ₀₀ − ρ₁₁`
5. **Result Serialization:** All results serialized to JSON using Pydantic models.
6. **Persistence:** Results stored in SQLite simulation history table.

### Auto-Simulation Strategy

| Circuit Size | Simulation Trigger |
|-------------|-------------------|
| 1–5 qubits | Automatic, debounced 500 ms after last circuit mutation, only if circuit is structurally valid |
| > 5 qubits | Manual Run button only |
| Any size, invalid circuit | No auto-simulation; display validation feedback |

The threshold (default: 5) is configurable in application settings. Users can always click Run to force simulation regardless of circuit size.

### Agent Architecture

The agent is implemented as a **LangGraph stateful graph** with a provider-independent LLM layer:

```
User Message
     │
     ▼
[Context Assembly Node]  ← pulls canonical circuit + simulation state from backend
     │
     ▼
[LLM Reasoning Node]  ← structured prompt with full context; uses configured provider
     │
     ▼
[Tool Router]  ← decides which tools to call
     │
     ├──► [Read Tools]      (inspect_circuit, get_quantum_state, etc.)
     ├──► [Write Tools]     (add_gate, remove_gate, replace_gate, etc.)
     └──► [Explain Tools]   (explain_gate_operation, explain_simulation_result)
          │
          ▼
[Validation Node]  ← validates proposed mutations before applying
          │
          ▼
[State Mutation Service]  ← applies validated mutations to canonical state + SQLite
          │
          ▼
[Broadcast Node]  ← pushes state update over WebSocket
          │
          ▼
[Response Synthesis Node]  ← generates natural-language explanation
```

### LLM Provider Architecture (Phase 4 — Revised)

**Key change from original plan:** The LLM provider is a **server-side decision**. Users never select, configure, or interact with LLM providers. API keys are exclusively on the backend.

The `LLMGateway` and `ProviderFactory` in `backend/app/core/agent/` read configuration from server environment variables:

```
# Production (server-side only — never committed to source control)
LLM_PROVIDER=groq              # groq | watsonx | openrouter | ollama
LLM_MODEL=qwen/qwen3.8-27b
GROQ_API_KEY=...               # Groq free-tier API key
WATSONX_API_KEY=...            # Optional: IBM watsonx fallback
WATSONX_PROJECT_ID=...
WATSONX_URL=...

# Development only
OLLAMA_BASE_URL=http://localhost:11434
```

A `ProviderFactory` returns a `BaseChatModel` instance. The LangGraph agent is fully provider-agnostic.

Configured providers and their role:

| Provider | Role | API Key | Deployment | Free Tier? |
|---------|------|---------|-----------|-----------|
| **Groq** | **Primary production** | Server-side `GROQ_API_KEY` | Production | Yes (1K RPD / 200K TPD) |
| IBM watsonx.ai | Secondary fallback | Server-side `WATSONX_*` vars | Optional | Yes (300K tokens/month) |
| OpenRouter | Optional adapter | Server-side key | Optional | Varies |
| Ollama | **Development only** | None | Local dev | Unlimited (local) |
| OpenAI | Not planned | — | — | No |
| Google Gemini | Excluded | — | — | Terms concerns |

**Rate limiting:** The LLMGateway enforces per-user (10 req/hr) and global (50 req/day configurable) limits in SQLite. When all providers are unavailable or quotas are exhausted, the agent returns a graceful message; deterministic features (circuit editor, Qiskit simulation) remain fully functional.

**See ADR-017, ADR-018, ADR-019, ADR-020 in `ARCHITECTURAL_DECISIONS.md` for detailed rationale.**

---

## D. Architecture Diagrams

### 1. High-Level System Architecture

```mermaid
graph TB
    subgraph Browser
        FE[React Frontend]
        WS_CLIENT[WebSocket Client]
    end

    subgraph Backend - FastAPI
        REST[REST API Layer]
        WS_SERVER[WebSocket Hub]
        CIRCUIT_SVC[Circuit Mutation Service]
        SIM_ENGINE[Qiskit/Aer Simulation Engine]
        AGENT[LangGraph Agent]
        STATE[Canonical State Store]
        PROVIDER[LLM Provider Layer]
        DB[(SQLite via SQLAlchemy)]
    end

    subgraph LLM - Configurable
        OLLAMA[Ollama - local default]
        OPENAI[OpenAI - optional]
        GROQ[Groq - optional]
        GEMINI[Gemini - optional]
        WATSONX[watsonx - optional]
    end

    FE -->|REST| REST
    FE -->|WS| WS_SERVER
    WS_CLIENT -->|WS| WS_SERVER
    REST --> CIRCUIT_SVC
    REST --> SIM_ENGINE
    REST --> AGENT
    AGENT --> CIRCUIT_SVC
    AGENT --> SIM_ENGINE
    AGENT --> PROVIDER
    PROVIDER -->|default| OLLAMA
    PROVIDER -.->|optional| OPENAI
    PROVIDER -.->|optional| GROQ
    PROVIDER -.->|optional| GEMINI
    PROVIDER -.->|optional| WATSONX
    CIRCUIT_SVC --> STATE
    CIRCUIT_SVC --> DB
    SIM_ENGINE --> STATE
    SIM_ENGINE --> DB
    STATE --> WS_SERVER
    WS_SERVER -->|push events| WS_CLIENT
```

### 2. Frontend Component Architecture

```mermaid
graph TD
    APP[App]
    APP --> TOPNAV[TopNav]
    APP --> WORKSPACE[Workspace Layout]
    APP --> SETTINGS[Settings Panel - LLM provider config]
    WORKSPACE --> LEFT[LeftPanel]
    WORKSPACE --> CENTER[CentralPanel]
    WORKSPACE --> RIGHT[RightPanel]
    WORKSPACE --> BOTTOM[BottomPanel - AgentChat]

    LEFT --> GATELIB[GateLibrary]
    LEFT --> QMGR[QubitManager]

    CENTER --> CIRCUIT[CircuitEditor - React Flow]
    CIRCUIT --> WIRES[QubitWires - horizontal]
    CIRCUIT --> GATES[GateNodes - column-snapping]
    CIRCUIT --> CTRL[ControlEdges - CNOT/CZ lines]
    CIRCUIT --> MEAS[MeasurementNodes]

    RIGHT --> BLOCH[BlochSpherePanel]
    BLOCH --> RENDERER[BlochSphereRenderer - Three.js]
    RIGHT --> INSPECTOR[StateInspector]
    RIGHT --> PROBPANEL[MeasurementPanel]

    BOTTOM --> CHAT[AgentChat]
    CHAT --> MSGLIST[MessageList]
    CHAT --> TOOLLOG[ToolActivityLog]
    CHAT --> INPUT[ChatInput]

    STORE[Zustand Store] -.->|reactive| CIRCUIT
    STORE -.->|reactive| RENDERER
    STORE -.->|reactive| INSPECTOR
    STORE -.->|reactive| CHAT
    WS[WebSocket] -->|events| STORE
```

### 3. Backend Service Architecture

```mermaid
graph TD
    CLIENT[Frontend Client]

    subgraph FastAPI
        ROUTER_C[circuit router]
        ROUTER_S[simulation router]
        ROUTER_A[agent router]
        ROUTER_SET[settings router]
        ROUTER_W[websocket router]

        MUT_SVC[Circuit Mutation Service]
        VALIDATOR[Circuit Validator]
        VERSION[Versioning Service]
        SIM[Simulation Engine - Qiskit/Aer]
        BLOCH_SVC[Bloch Vector Service]
        AGENT_GRAPH[LangGraph Agent]
        TOOLS[Agent Tools]
        PROVIDER[LLM Provider Factory]
        STATE_STORE[Canonical State Store]
        EVENT_BUS[Event Bus]
        REPO[Repository Layer - DB agnostic]
    end

    SQLITE[(SQLite)]
    LLM[Configured LLM - Ollama default]

    CLIENT --> ROUTER_C
    CLIENT --> ROUTER_S
    CLIENT --> ROUTER_A
    CLIENT --> ROUTER_SET
    CLIENT --> ROUTER_W

    ROUTER_C --> MUT_SVC
    MUT_SVC --> VALIDATOR
    MUT_SVC --> VERSION
    MUT_SVC --> STATE_STORE
    MUT_SVC --> REPO

    ROUTER_S --> SIM
    SIM --> BLOCH_SVC
    SIM --> STATE_STORE
    SIM --> REPO

    ROUTER_A --> AGENT_GRAPH
    AGENT_GRAPH --> TOOLS
    TOOLS --> MUT_SVC
    TOOLS --> SIM
    AGENT_GRAPH --> PROVIDER
    PROVIDER --> LLM

    STATE_STORE --> EVENT_BUS
    EVENT_BUS --> ROUTER_W
    REPO --> SQLITE
```

### 4. AI Agent and Tool-Calling Workflow

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant AG as Agent - LangGraph
    participant CTX as Context Assembler
    participant LLM as LLM - Ollama default
    participant TOOLS as Tool Executor
    participant MUT as Mutation Service
    participant SIM as Simulation Engine
    participant WS as WebSocket Hub
    participant DB as SQLite

    U->>FE: "Create a Bell state"
    FE->>AG: POST /agent/chat
    AG->>CTX: Assemble context
    CTX-->>AG: circuit_json + state + version
    AG->>LLM: Prompt with context + tool definitions
    LLM-->>AG: Tool call: add_gate H qubit=0
    AG->>TOOLS: Execute add_gate
    TOOLS->>MUT: Validate + apply mutation
    MUT->>DB: Persist circuit history
    MUT-->>TOOLS: Updated circuit v2
    AG->>LLM: Continue reasoning
    LLM-->>AG: Tool call: add_gate CNOT control=0 target=1
    AG->>TOOLS: Execute add_gate
    TOOLS->>MUT: Validate + apply
    MUT->>DB: Persist
    MUT-->>TOOLS: Circuit v3
    AG->>TOOLS: simulate_circuit
    TOOLS->>SIM: Run statevector
    SIM-->>TOOLS: Statevector + Bloch vectors
    SIM->>DB: Persist simulation result
    AG->>LLM: Final synthesis
    LLM-->>AG: Explanation text
    AG->>WS: Broadcast state_updated
    WS-->>FE: circuit v3 + results
    AG-->>FE: Agent response
    FE->>U: Updated circuit + Bloch spheres + explanation
```

### 5. Quantum Circuit Execution Workflow

```mermaid
flowchart TD
    A[User clicks Run / Agent calls simulate_circuit / Auto-simulation trigger]
    A --> AA{Circuit size check}
    AA -->|Auto and over 5 qubits| AB[Skip - mark stale - require manual Run]
    AA -->|Manual Run or under 5 qubits| B[Fetch canonical circuit JSON]
    B --> C[Build Qiskit QuantumCircuit from JSON]
    C --> D{Structural validation}
    D -->|Invalid| E[Return validation error - no simulation]
    D -->|Valid| F[Run AerSimulator - statevector mode]
    F --> G[Extract statevector]
    G --> H[Compute basis-state probabilities]
    G --> I[Compute partial traces per qubit]
    I --> J[Compute reduced density matrices]
    J --> K[Compute Bloch vectors from density matrices]
    H --> L[Assemble SimulationResult]
    K --> L
    L --> M[Serialize via Pydantic]
    M --> N[Persist to SQLite simulation_results table]
    N --> O[Update canonical in-memory state]
    O --> P[Broadcast simulation_complete via WebSocket]
    P --> Q[Frontend Zustand store updates]
    Q --> R[BlochSphereRenderer re-renders]
    Q --> S[StateInspector re-renders]
```

### 6. State Synchronization Workflow

```mermaid
sequenceDiagram
    participant USER as User - Manual Edit
    participant FE as Frontend
    participant STORE as Zustand Store
    participant WS as WebSocket
    participant BE as Backend State
    participant DB as SQLite
    participant AGENT as Agent

    USER->>FE: Drag gate onto circuit
    FE->>BE: POST /circuit/gates {gate, position, circuit_version}
    BE->>BE: Validate circuit_version matches current
    BE->>BE: Apply mutation, increment version
    BE->>DB: Persist mutation to circuit_history
    BE-->>FE: HTTP 200 Updated circuit v+1
    BE->>WS: Broadcast circuit_updated event
    WS-->>FE: circuit_updated {circuit, version}
    FE->>STORE: Update circuit state
    STORE-->>FE: Re-render CircuitEditor

    Note over AGENT: Agent always reads version before acting
    AGENT->>BE: inspect_circuit
    BE-->>AGENT: circuit_json + version
    AGENT->>BE: add_gate {gate, version: current}
    BE->>BE: Check version matches
    alt Version matches
        BE->>DB: Persist mutation
        BE->>WS: Broadcast circuit_updated
        WS-->>FE: Update all panels
    else Version conflict
        BE-->>AGENT: Error - version conflict - re-inspect
        AGENT->>BE: Re-inspect circuit
    end
```

### 7. Circuit Modification and Validation Workflow

```mermaid
flowchart TD
    A[Modification Request - User or Agent]
    A --> B[Parse mutation intent]
    B --> C[Frontend structural check]
    C -->|Fail| D[UI error message]
    C -->|Pass| E[POST mutation to backend]
    E --> F[Pydantic schema validation]
    F -->|Fail| G[422 Validation Error]
    F -->|Pass| H[Quantum circuit validator]
    H --> I{Validation level}
    I -->|Structural error| J[Invalid qubit refs / missing params]
    I -->|Quantum warning| K[Valid but potentially unintended]
    I -->|Valid| L[Apply to canonical state]
    J --> M[Return error with explanation]
    K --> N[Apply with warning metadata]
    L --> O[Increment version]
    N --> O
    O --> P[Persist to SQLite]
    P --> Q[Broadcast circuit_updated event]
    Q --> R[Frontend updates all modules]
    R --> S{Auto-simulate?}
    S -->|Yes - under 5 qubits and valid| T[Run simulation - debounced 500ms]
    S -->|No| U[Mark simulation as stale]
    T --> V[Broadcast simulation_complete]
    V --> W[Update Bloch spheres and state inspector]
```

---

## E. Data Architecture

### Circuit JSON Schema

```json
{
  "circuit_id": "uuid",
  "project_id": "uuid",
  "name": "Bell State",
  "version": 3,
  "created_at": "ISO8601",
  "updated_at": "ISO8601",
  "num_qubits": 2,
  "qubits": [
    { "id": "q0", "index": 0, "label": "q[0]", "initial_state": "|0>" },
    { "id": "q1", "index": 1, "label": "q[1]", "initial_state": "|0>" }
  ],
  "gates": [
    {
      "id": "gate_001",
      "type": "H",
      "targets": ["q0"],
      "controls": [],
      "parameters": {},
      "step": 0,
      "position": { "column": 0, "row": 0 }
    },
    {
      "id": "gate_002",
      "type": "CNOT",
      "targets": ["q1"],
      "controls": ["q0"],
      "parameters": {},
      "step": 1,
      "position": { "column": 1, "row": 0 }
    }
  ],
  "measurements": [],
  "metadata": {
    "author": "user",
    "tags": [],
    "description": ""
  }
}
```

### Gate Representation

```json
{
  "id": "gate_uuid",
  "type": "RX",
  "targets": ["q0"],
  "controls": [],
  "parameters": { "theta": 1.5707963 },
  "step": 2,
  "position": { "column": 2, "row": 0 },
  "validation_status": "valid | warning | error",
  "validation_message": ""
}
```

**Supported gate types:** `H`, `X`, `Y`, `Z`, `S`, `Sdg`, `T`, `Tdg`, `SX`, `SXdg`, `RX`, `RY`, `RZ`, `CNOT`, `CZ`, `SWAP`, `CCX`, `Measure`

### Quantum State Representation

```json
{
  "circuit_version": 3,
  "num_qubits": 2,
  "statevector": [
    { "basis": "00", "amplitude_re": 0.7071, "amplitude_im": 0.0, "probability": 0.5 },
    { "basis": "11", "amplitude_re": 0.7071, "amplitude_im": 0.0, "probability": 0.5 }
  ],
  "per_qubit": [
    {
      "qubit_id": "q0",
      "bloch_vector": { "x": 0.0, "y": 0.0, "z": 0.0 },
      "is_mixed": true,
      "purity": 0.5
    }
  ],
  "entanglement_info": {
    "is_entangled": true,
    "entangled_pairs": [["q0", "q1"]]
  },
  "execution_step": null,
  "simulated_at": "ISO8601"
}
```

### Agent Context Schema

```json
{
  "session_id": "uuid",
  "circuit_version": 3,
  "llm_provider": "ollama",
  "llm_model": "llama3.2",
  "circuit_summary": {
    "num_qubits": 2,
    "num_gates": 2,
    "gate_sequence": ["H on q[0]", "CNOT control=q[0] target=q[1]"],
    "has_measurements": false
  },
  "simulation_state": {
    "is_stale": false,
    "last_simulated_version": 3,
    "top_states": [{"basis": "00", "probability": 0.5}, {"basis": "11", "probability": 0.5}]
  },
  "selected_qubit": "q0",
  "selected_gate": null,
  "validation_errors": [],
  "validation_warnings": [],
  "recent_changes": [
    { "action": "add_gate", "gate": "H", "qubit": "q0", "version": 2 },
    { "action": "add_gate", "gate": "CNOT", "control": "q0", "target": "q1", "version": 3 }
  ],
  "conversation_history": []
}
```

### Circuit Versioning

Every mutation increments the `version` integer on the circuit document. The backend rejects mutations that reference a stale version. All mutations are logged in the `circuit_history` SQLite table with the previous and new JSON snapshot — enabling full undo/redo and rollback.

### Event Model

| Event Name | Payload | Trigger |
|------------|---------|---------|
| `circuit_updated` | `{circuit, version}` | Any circuit mutation |
| `simulation_complete` | `{simulation_result, version}` | Simulation finishes |
| `simulation_stale` | `{version}` | Circuit mutated without re-simulation |
| `agent_tool_called` | `{tool_name, args, result_summary}` | Agent executes a tool |
| `agent_response` | `{message, modifications_summary}` | Agent finishes response |
| `validation_result` | `{errors, warnings, version}` | Validation runs |

---

## F. Agent Specification

See [`AGENT_SPECIFICATION.md`](AGENT_SPECIFICATION.md) for the complete agent specification.

---

## G. API Specification

See [`API_DESIGN.md`](API_DESIGN.md) for the complete API specification.

---

## H. Technology Decisions

See [`TECH_STACK.md`](TECH_STACK.md) and [`ARCHITECTURAL_DECISIONS.md`](ARCHITECTURAL_DECISIONS.md) for technology evaluations and decisions.

---

## I. Security and Reliability

### API Key Protection

- All LLM API keys stored as environment variables on the backend server only
- Keys provided via the Settings UI are sent over HTTPS to the backend and stored in-process or in a local secrets file; they are never stored in browser localStorage, cookies, or URL parameters
- Backend uses `python-dotenv` in development
- Ollama requires no API key — zero exposure risk in the default configuration

### Agent Tool Security

- The LLM can only call a fixed, explicitly defined tool set
- Tools are implemented in backend Python code; the LLM never executes arbitrary code
- Each tool validates its inputs via Pydantic before execution
- All circuit-mutating tools pass through the validated circuit mutation service
- Read tools are side-effect-free

### Prompt Injection Mitigation

- System prompt clearly separates user instructions from circuit data context
- Circuit data is injected as structured JSON, not as freeform text
- User messages are treated as untrusted input; tool calls are always validated regardless of message content
- Agent cannot call tools outside its declared tool registry
- Locally hosted Ollama reduces data exposure compared to cloud providers

### Input Validation

- Frontend: TypeScript type guards + Zod schema validation before API calls
- Backend: Pydantic models validate all request bodies; FastAPI raises 422 on schema errors
- Quantum layer: Qiskit validates circuit structure during `QuantumCircuit` construction

### State Consistency

- One canonical state per session, stored in the backend state store
- All mutations go through `mutations.py`; no direct state modification from routes
- WebSocket broadcasts ensure frontend is always notified
- Version conflict detection prevents stale mutations from both users and agents
- SQLite persistence ensures state survives backend restarts

### Recovery Mechanisms

- Circuit history table (SQLite) enables rollback to any previous circuit version
- Frontend undo/redo stack mirrors circuit history
- Simulation errors return structured error responses; frontend shows error state without corrupting circuit
- Agent tool failures are caught, logged, and reported as agent error messages; they do not corrupt state

---

## J. Testing and Evaluation

### Quantum Correctness Tests

- Unit tests for each gate: verify Bloch vector transformation matches theoretical prediction
- State-vector tests: verify amplitudes after gate sequences match Qiskit reference output
- Bell state test: verify `|00⟩ + |11⟩ / √2` is produced by H + CNOT
- Entanglement detection test: verify `is_entangled` flag and `purity` values for entangled qubits
- Measurement probability tests: verify probabilities sum to 1.0
- Bloch vector derivation tests: verify reduced density matrix → Bloch vector conversion
- Regression tests for all 13 original gates from `index 1.html`

### Frontend Tests

- React Testing Library: unit tests for all components
- Circuit editor: gate drag-and-drop, gate placement, gate removal
- Bloch sphere: verify renderer accepts Bloch vector props and updates arrow direction
- State inspector: verify amplitude table renders correct values
- Agent chat: verify message submission and response rendering
- Zustand store: verify state mutations and WebSocket event handling

### Backend Tests

- pytest unit tests for each mutation function
- pytest unit tests for circuit validator (valid circuits, structural errors, quantum warnings)
- pytest unit tests for simulation engine (state-vector extraction, Bloch vector computation)
- API integration tests with httpx TestClient for all endpoints
- WebSocket tests: verify broadcast on mutation
- SQLite persistence tests: verify circuit survives backend restart

### Agent Tool Tests

- Each agent tool tested in isolation with mock circuit state
- Verify tools return correct output schema
- Verify mutation tools correctly call mutation service
- Verify read tools return accurate current state
- Test version conflict detection in write tools
- Test agent with Ollama (local) to ensure zero-cost testability

### End-to-End Tests

- Playwright E2E: create Bell state via agent prompt, verify circuit editor updates, verify Bloch sphere shows mixed states
- Playwright E2E: manually drag H gate, verify auto-simulation fires for 2-qubit circuit
- Playwright E2E: build 6-qubit circuit, verify auto-simulation does NOT fire, verify Run button required
- Playwright E2E: agent removes a gate, verify undo restores previous state
- Playwright E2E: restart backend, reload page, verify circuit is still present (SQLite persistence)

### Agent Evaluation Metrics

- **Task completion rate:** % of natural-language requests that produce correct circuit modifications
- **Tool selection accuracy:** % of agent turns where the correct tools are called
- **Hallucination rate:** % of agent responses that assert incorrect quantum facts
- **Context retention:** ability to refer to previous operations correctly
- Evaluated against a fixed benchmark of 20 circuit creation/modification tasks
- Evaluation must pass with Ollama (zero-cost); cloud provider evaluation is supplementary

---

## K. Development Roadmap

See [`ROADMAP.md`](ROADMAP.md) for the complete phase-by-phase roadmap.

---

## L. Repository Structure

```
qubitlab/
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   │   ├── TopNav.tsx
│   │   │   │   ├── LeftPanel.tsx
│   │   │   │   ├── RightPanel.tsx
│   │   │   │   ├── BottomPanel.tsx
│   │   │   │   └── SettingsPanel.tsx       (LLM provider selection)
│   │   │   ├── circuit/
│   │   │   │   ├── CircuitEditor.tsx       (React Flow wrapper)
│   │   │   │   ├── GateNode.tsx            (custom React Flow node)
│   │   │   │   ├── ControlEdge.tsx         (CNOT control line)
│   │   │   │   ├── GateLibrary.tsx
│   │   │   │   ├── QubitManager.tsx
│   │   │   │   └── MeasurementNode.tsx
│   │   │   ├── bloch/
│   │   │   │   ├── BlochSpherePanel.tsx
│   │   │   │   └── BlochSphereRenderer.tsx (Three.js, extracted from index 1.html)
│   │   │   ├── inspector/
│   │   │   │   ├── StateInspector.tsx
│   │   │   │   ├── StateVectorTable.tsx
│   │   │   │   ├── AmplitudesPanel.tsx
│   │   │   │   └── MeasurementPanel.tsx
│   │   │   └── agent/
│   │   │       ├── AgentChat.tsx
│   │   │       ├── MessageList.tsx
│   │   │       ├── ToolActivityLog.tsx
│   │   │       └── ChatInput.tsx
│   │   ├── store/
│   │   │   ├── circuitStore.ts
│   │   │   ├── simulationStore.ts
│   │   │   ├── agentStore.ts
│   │   │   ├── settingsStore.ts            (LLM provider, model, UI preferences)
│   │   │   └── uiStore.ts
│   │   ├── hooks/
│   │   │   ├── useWebSocket.ts
│   │   │   ├── useCircuitMutations.ts
│   │   │   └── useSimulation.ts
│   │   ├── api/
│   │   │   ├── circuitApi.ts
│   │   │   ├── simulationApi.ts
│   │   │   ├── agentApi.ts
│   │   │   └── settingsApi.ts
│   │   ├── types/
│   │   │   ├── circuit.ts
│   │   │   ├── simulation.ts
│   │   │   ├── agent.ts
│   │   │   └── settings.ts
│   │   ├── utils/
│   │   │   ├── blochCoordinates.ts
│   │   │   └── stateLabels.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── index.html
│   ├── vite.config.ts
│   ├── tsconfig.json
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routers/
│   │   │   │   ├── circuit.py
│   │   │   │   ├── simulation.py
│   │   │   │   ├── agent.py
│   │   │   │   ├── settings.py
│   │   │   │   └── ws.py
│   │   │   └── middleware/
│   │   │       └── validation.py
│   │   ├── core/
│   │   │   ├── circuit/
│   │   │   │   ├── models.py
│   │   │   │   ├── mutations.py
│   │   │   │   ├── validator.py
│   │   │   │   └── versioning.py
│   │   │   ├── simulation/
│   │   │   │   ├── engine.py
│   │   │   │   ├── bloch.py
│   │   │   │   └── results.py
│   │   │   ├── agent/
│   │   │   │   ├── graph.py
│   │   │   │   ├── tools.py
│   │   │   │   ├── context.py
│   │   │   │   ├── providers.py           (Ollama default + optional providers)
│   │   │   │   └── memory.py
│   │   │   └── state/
│   │   │       ├── store.py
│   │   │       └── events.py
│   │   ├── db/
│   │   │   ├── database.py                (SQLite setup, SQLAlchemy engine)
│   │   │   ├── models.py                  (ORM models)
│   │   │   ├── repositories.py            (DB-agnostic data access interface)
│   │   │   └── migrations/                (Alembic scripts)
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   │   ├── unit/
│   │   │   ├── test_circuit_validator.py
│   │   │   ├── test_simulation_engine.py
│   │   │   ├── test_bloch_vectors.py
│   │   │   ├── test_agent_tools.py
│   │   │   └── test_persistence.py
│   │   └── integration/
│   │       ├── test_circuit_api.py
│   │       ├── test_simulation_api.py
│   │       └── test_agent_api.py
│   ├── data/                              (SQLite database file location)
│   │   └── qubitlab.db                   (created at first run)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ROADMAP.md
│   ├── TECH_STACK.md
│   ├── AGENT_SPECIFICATION.md
│   ├── API_DESIGN.md
│   ├── DATA_MODELS.md
│   └── ARCHITECTURAL_DECISIONS.md
├── docker-compose.yml
├── .gitignore
└── README.md
```

---

## M. Architectural Risks and Remaining Open Questions

| Risk | Severity | Mitigation |
|------|----------|-----------|
| Ollama tool-calling reliability | High | Evaluate `llama3.2`, `mistral-nemo`, and `qwen2.5` during Phase 4; document which models pass agent evaluation |
| React Flow layout constraints for quantum circuit visualization | Medium | Custom node types enforce quantum wire layout; SVG fallback documented in ARCHITECTURAL_DECISIONS.md |
| Qiskit Aer simulation performance for large circuits | Medium | Limit UI to 10 qubits initially; async simulation with status polling |
| LangGraph agent context window exhaustion with Ollama local models | Medium | Context compression: summary not full JSON; smaller models have shorter context windows |
| Agent generating mathematically incorrect explanations | High | Agent never performs calculations; all numbers come from simulation results |
| SQLite concurrent write contention | Low | Single-user local deployment; WAL mode enabled; not an issue until multi-user Phase 6+ |
| Three.js integration inside React lifecycle | Low | Well-established pattern using useEffect/useRef; no known blocking issues |
| Mixed quantum state visualization UX | Medium | Bloch sphere shows mixed state indicator when purity < 1; UX requires design iteration |

### Resolved Questions

All open questions from v1.0 are now resolved:

1. **Default LLM provider:** Ollama (local, zero-cost). External providers are optional.
2. **Auto-simulation threshold:** ≤ 5 qubits auto-simulates (debounced); > 5 requires explicit Run. Configurable.
3. **Persistent storage:** SQLite from Phase 1. PostgreSQL migration evaluated in Phase 6.
4. **Circuit editor:** React Flow with custom quantum-specific nodes and edges. Custom SVG canvas is a documented fallback.
5. **pgvector:** Deferred to Phase 5–6; not required for core functionality.

---

## N. Phase 5 Verified System Extensions

In Phase 5 (see [`PHASE_5_ARCHITECTURE.md`](PHASE_5_ARCHITECTURE.md)), the platform evolved from a read-only conversational assistant into a transparent, approval-guarded agentic workspace:

- **Backend Additions:** `app/api/dependencies.py` (unified session cookie/header ownership checks), `app/core/circuit/diff.py` (semantic version comparison), `app/core/circuit/exporter.py` + `app/api/routers/export.py` (OpenQASM 2.0/3.0, JSON, CSV, Markdown reports), extended `app/api/ws.py` (`emit_from_thread` bridging LangGraph worker threads to asyncio WebSocket loops), extended `app/core/simulation/*` (density matrices & persisted measurements), and proposal-staged agent write tools + execution/activity/approval persistence in `app/core/agent/*` and `app/db/*` (Alembic `0004_phase5_agentic`).
- **Frontend Additions:** `vite.config.ts` WebSocket proxying on `/api`, unified `credentials: 'include'` API clients + `exportApi.ts`, expanded `agentStore.ts` + `useSimulationWebSocket.ts` REST reconnect recovery, `ApprovalCard`, `AgentActivityPanel`, `SourceTracePanel`, `CircuitHistoryPanel`, `ExportPanel`, plus `Density Matrix` and provenance views inside `QuantumStateInspector` and `WorkloadsView`.

---

## O. Phase 6 Production Architecture & Hardening

In Phase 6 (see [`PHASE_6_IMPLEMENTATION_REPORT.md`](PHASE_6_IMPLEMENTATION_REPORT.md)), QubitLab was hardened into a public single-container deployment:

- **Edge & ASGI Security Middleware (`app/api/middleware/security.py`):** Enforces `X-Request-ID` correlation, OWASP security headers (`CSP` without inline script exemptions via [`frontend/public/theme-init.js`](frontend/public/theme-init.js), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, `HSTS` in prod), `1 MB` payload limits (`413`), sliding-window HTTP rate limiting (`429`), wildcard CORS removal in production, and secret-redacted 500 handling.
- **Session Lifecycle (`user_sessions`, Alembic `0005_phase6_production`):** Server-tracked session TTL, HTTP/WebSocket revocation (`POST /api/v1/settings/session/revoke` -> `401 SESSION_REVOKED`/`1008`), and production `COOKIE_SECURE` cookie hardening.
- **Simulation Resource Bounds & Vectorized Partial Trace:** `app/core/simulation/limits.py` bounds qubit count (`MAX_CIRCUIT_QUBITS=12`), gate count (`500`), estimated statevector memory (`64 MB`), measurement shots (`20000`), worker concurrency (`4`), and execution timeout (`15.0s`), while vectorized NumPy BLAS `partial_trace_qubit()` (`bloch.py`) and $O(N)$ product-state preparation (`engine.py`) keep 12-qubit statevector simulations under `40 ms`.
- **Observability & Online Backups:** `structlog` JSON/console logging bound to `request_id`, `/health/live` & `/health/ready` probes, `/api/v1/metrics` telemetry (`psutil`), `sqlite3.Connection.backup()` online snapshotting (`app/db/backup.py`, `scripts/backup_db.py`), and a unified single linear Alembic history (`0001 -> 0002 -> 0003 -> 0004 -> 0005`).
- **Delivery & Code Splitting:** Vite `manualChunks` + `React.lazy` views/panels cut entry JS from `1,042.73 kB` to `98.24 kB`; `ErrorBoundary` isolates canvas/3D/drawer faults; multi-stage [`Dockerfile`](Dockerfile), [`render.yaml`](render.yaml), and [`.github/workflows/ci.yml`](.github/workflows/ci.yml) automate CI and single-container Render hosting (`FRONTEND_DIST_DIR=/app/frontend/dist`).
