# QubitLab — Phase 4 Implementation Plan
# Context-Aware Agentic AI Assistant

> **Status:** Planning — Not yet implemented.  
> **Phase:** 4 of 6  
> **Prerequisites:** Phase 3 complete ✅ (147 tests passing)  
> **Date:** 2026-12-02  
> **Approval required before implementation begins.**

---

## Executive Summary

Phase 4 builds the AI agent that transforms QubitLab from a manual circuit editor and simulator into an intelligent, conversational quantum computing environment. The agent understands the user's current circuit and simulation state, answers questions, explains quantum operations, and (in Phase 5) modifies circuits through natural language.

Phase 4 scope is deliberately limited to **read-only agent capabilities** — the agent can inspect and explain, but circuit modification is reserved for Phase 5. This keeps Phase 4 focused, testable, and reversible.

**Central design principle:** The quantum simulation engine (Qiskit/Qiskit Aer) is the mathematical source of truth. The LLM never performs quantum calculations. All numerical results, amplitudes, probabilities, and Bloch coordinates come from the simulation engine.

---

## Part 1: Architectural Decisions

### 1.1 LLM Provider Strategy

#### Problem

QubitLab is intended to be a publicly accessible web application. Users must be able to open the application and use the AI assistant without installing any local software, configuring API keys, or selecting an LLM provider. The AI experience must be managed entirely by the application backend.

This is a fundamental shift from the previous architecture (ADR-006, ADR-007), which designated Ollama as the default provider — a design suited for local development but unsuitable for a hosted public application.

#### Decision: Server-side LLM Gateway with Groq as Primary Provider

The backend implements a **provider-independent LLM Gateway** (`app/core/agent/providers.py`) that:

1. Abstracts the LLM provider from LangGraph and all agent code.
2. Reads all credentials exclusively from server-side environment variables or deployment secrets.
3. Never exposes API keys to the frontend.
4. Supports multiple named provider adapters, selectable via configuration.
5. Manages retries, timeouts, rate limiting, and quota tracking internally.

#### Provider Selection

**Primary: Groq (Free Tier)**

| Property | Detail |
|----------|--------|
| Provider | Groq (GroqCloud) |
| SDK | `groq==1.7.0` / `langchain-groq==1.2.1` |
| Recommended model | `qwen/qwen3.8-27b` (tool calling, 131K context, $0.80/$4.00 per 1M tokens) |
| Alternative model | `openai/gpt-oss-20b` ($0.17/$0.36 per 1M tokens, 1000 t/s) |
| Free tier RPM | 30 |
| Free tier RPD | 1,000 |
| Free tier TPM | 8,000 |
| Free tier TPD | 200,000 |
| Context window | 131,072 tokens |
| Tool calling | ✅ Supported |
| Data retention | Not retained by default; ZDR available |
| Data location | GCP US |
| Configuration | `GROQ_API_KEY` environment variable (server-side only) |

**Critical quota limitation:** 1,000 requests/day and 200,000 tokens/day on the free tier is **not sufficient for unlimited public usage**. At typical agent invocations of ~2,000 tokens per interaction, the free tier supports approximately 100 AI interactions per day globally across all users. This must be documented clearly, and per-user rate limiting must be enforced.

**Secondary: IBM watsonx.ai (Lite Tier)**

| Property | Detail |
|----------|--------|
| Provider | IBM watsonx.ai |
| SDK | `ibm-watsonx-ai==1.9.1` / `langchain-ibm==1.1.2` |
| Recommended model | `mistral-large-instruct-2411` or `granite-4-h-small` |
| Lite tier tokens | 300,000 tokens/month |
| Lite tier rate | 2 inference requests/second |
| Context window | Varies by model (typically 32K–128K) |
| Tool calling | ✅ Supported (Mistral Large 2, Granite 4.0) |
| Configuration | `WATSONX_API_KEY`, `WATSONX_PROJECT_ID`, `WATSONX_URL` |
| Activation condition | Only when explicitly configured and free quota verified |

The watsonx Lite tier is **even more restricted** than Groq's free tier (300K tokens/month ≈ ~150 interactions/month). It is a secondary fallback only, not a primary deployment target.

**Development-only: Ollama**

Ollama remains the recommended provider for local development and testing. It is never deployed to the public hosting environment. It requires no API key and has no quota limits.

| Property | Detail |
|----------|--------|
| Provider | Ollama (local) |
| SDK | `langchain-ollama==1.2.0` |
| Recommended models | `qwen2.5:7b`, `llama3.1:8b` |
| Tool calling | ✅ Supported |
| Cost | Free |
| Restriction | Development-only; not for public deployment |
| Configuration | `OLLAMA_BASE_URL=http://localhost:11434` |

**Optional: OpenRouter**

OpenRouter provides access to multiple models through a single API. It is an optional adapter only. Its free model availability, request limits, and data handling policies depend on individual model providers and change frequently. Any use requires a fresh review of applicable terms.

**Excluded: Google Gemini (free tier)**

The Gemini API free tier is excluded as a default or fallback provider. Its current API terms impose restrictions relevant to applications likely to be accessed by under-18 users, and unpaid-tier data handling raises additional concerns. Any future consideration requires a fresh review of the applicable terms and data policies.

#### Provider Fallback and Quota Management

```
Request → Gateway
  → Check per-user rate limit (SQLite counter)
  → Check global daily budget
  → Select primary configured provider (Groq)
  → If unavailable or quota exceeded:
      → Check secondary configured provider (watsonx if configured)
      → If none available:
          → Return graceful degradation message
  → Execute with retry (3 attempts, exponential back-off)
  → Log usage (provider, tokens, latency, error if any)
  → Return response
```

**Graceful degradation message (shown in chat UI):**
> "AI assistance is temporarily unavailable. The request quota has been reached. Please try again later. The circuit editor and simulator continue to work normally."

**Deterministic features (circuit editor, Qiskit simulation, Bloch sphere, state inspector) must always work regardless of AI availability.**

**Zero-purchase constraint acknowledgement:**  
Free-tier hosted LLM inference cannot guarantee unlimited public usage. The initial architecture targets free quotas for demonstration and development. Any production deployment serving many users will require either a paid Groq plan, a self-hosted model, or explicit capacity planning. This is a known limitation, not a bug.

---

### 1.2 LangGraph Version Strategy

#### Verified Versions (as of 2026-12-02)

| Package | Version | Python | Notes |
|---------|---------|--------|-------|
| `langgraph` | **1.2.25** | 3.10+ | Latest stable, Production/Stable |
| `langgraph-checkpoint-sqlite` | **3.1.3** | 3.10+ | SQLite-backed checkpointing for agent execution memory |
| `langchain-groq` | **1.2.1** | 3.9+ | Groq provider adapter |
| `langchain-ollama` | **1.2.0** | 3.11+ | Ollama provider adapter |
| `langchain-ibm` | **1.1.2** | 3.9+ | IBM watsonx adapter |

#### LangGraph 1.x API — Key Patterns Used

LangGraph 1.x uses `StateGraph` with typed `TypedDict` state, `@tool` decorated functions, `create_react_agent` for simple agents or explicit graph construction for complex workflows. The `SqliteSaver` from `langgraph-checkpoint-sqlite` provides workflow state persistence.

```python
# LangGraph 1.x canonical pattern (Phase 4)
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.prebuilt import create_react_agent

# Agent state is a TypedDict
# Tools are @tool decorated functions
# Checkpointer provides persistence and human-in-the-loop
```

**Important change from 0.x:** LangGraph 1.x changed the `MemorySaver` and `SqliteSaver` initialization API. `SqliteSaver.from_conn_string(path)` is the current pattern. `MemorySaver` is for in-memory testing only. `langgraph-checkpoint-sqlite` requires `sqlite-vec>=0.1.6` and `aiosqlite>=0.20`.

**Python version:** `langgraph-checkpoint-sqlite` 3.x requires Python ≥ 3.10. The project machine runs Python 3.14.5. ✅ Compatible.

#### Pinned Dependencies (Phase 4)

```
langgraph==1.2.25
langgraph-checkpoint-sqlite==3.1.3
langchain-groq==1.2.1
langchain-ollama==1.2.0
langchain-ibm==1.1.2
ibm-watsonx-ai==1.9.1
groq==1.7.0
aiosqlite>=0.20
sqlite-vec>=0.1.6
```

---

### 1.3 Hybrid Memory Architecture

The agent uses three clearly separated memory layers. These must never be conflated.

#### Layer A: Conversation Memory

**Purpose:** Persist the user's conversation history across browser sessions, page reloads, and server restarts.

**What it stores:**
- User messages (role: `user`)
- Agent responses (role: `assistant`)
- Tool call records (tool name, inputs, outputs) — for display in the UI
- Timestamps

**What it does NOT store:**
- Raw circuit JSON (too large; retrieved fresh from DB)
- Simulation results (retrieved fresh from DB)
- Numerical quantum data (computed by Qiskit; not stored in conversation memory)

**Implementation:**
- New DB table: `conversation_messages(id, project_id, circuit_id, thread_id, role, content, tool_name, tool_input_json, tool_output_json, created_at)`
- Thread ID format: `circuit_{circuit_id}` — ties each conversation to a specific circuit
- When user opens a circuit: load last N messages (default 20) as context window seed
- When context exceeds token budget: summarize older turns using the LLM and store summary
- Users can explicitly clear conversation history (DELETE from `conversation_messages` where `circuit_id = ?`)

**Retention policy:** Conversation messages are stored locally in SQLite. No conversation data is sent to external services beyond what is included in the LLM API request (which is not retained by Groq by default).

#### Layer B: Circuit Context Memory

**Purpose:** Ensure the agent always understands the actual current state of the quantum circuit and simulation.

**This is the most critical memory layer. It is ALWAYS retrieved fresh from the backend database before any agent action.**

**What it contains (assembled by `ContextAssembler`):**

```python
@dataclass
class AgentCircuitContext:
    # Circuit identity
    circuit_id: str
    circuit_version: int
    name: str
    num_qubits: int
    
    # Circuit structure (compact summary, not raw JSON)
    qubit_labels: list[str]
    gate_summary: str           # e.g. "H(q0) → CNOT(q0→q1) → Z(q1)"
    gate_count: int
    has_controlled_gates: bool
    
    # Simulation state
    simulation_status: str      # "completed" | "stale" | "not_run"
    statevector_summary: str    # top N basis states with probabilities
    entanglement_summary: str   # e.g. "q0 and q1 are entangled (purity=0.50)"
    measurement_summary: str    # if available
    
    # UI selection (what user has selected)
    selected_qubit: str | None
    selected_gate_id: str | None
    
    # Validation
    validation_issues: list[str]  # only errors/warnings
```

**Rules for circuit context:**
1. Always retrieved from the canonical database immediately before the agent reasoning node.
2. Circuit version is included in every agent action. If the circuit version changes during agent execution, the action is aborted and the context is refreshed.
3. The LLM receives a compact text summary, not raw JSON, to minimize token usage with smaller models.
4. Numerical values (probabilities, Bloch coordinates) in the context come from Qiskit simulation results, never from LLM generation.

#### Layer C: Agent Execution Memory (LangGraph Checkpointing)

**Purpose:** Persist the state of multi-step LangGraph workflows, enabling recovery from failures and human-in-the-loop interruptions.

**What it stores:**
- LangGraph graph state (current node, pending tool calls, intermediate results)
- Thread-scoped state (one thread per circuit_id per session)

**Implementation:**
- `langgraph-checkpoint-sqlite` with `SqliteSaver`
- Stored in `backend/data/qubitlab.db` (same SQLite file, separate tables managed by LangGraph)
- Thread ID: same as conversation thread ID (`circuit_{circuit_id}`)
- Enables: workflow resume after interruption, human approval checkpoints, duplicate-action prevention

**What it does NOT replace:**
- Conversation history (Layer A) — that is a separate concern
- Circuit state (Layer B) — always retrieved from the main DB, never from checkpoint state

#### Memory Layer Separation Summary

| Layer | Responsibility | Implementation | Source of Truth |
|-------|--------------|----------------|----------------|
| A: Conversation | User messages, agent responses | `conversation_messages` table | SQLite |
| B: Circuit Context | Current circuit + simulation | `circuits` + `simulation_results` tables | SQLite (canonical) |
| C: Execution | LangGraph workflow state | LangGraph SqliteSaver | SQLite (checkpointer) |

**Critical rule:** Layer B (circuit state) always overrides Layer A (conversation). If the conversation mentions "the CNOT gate we added earlier" but the circuit no longer contains a CNOT gate, the agent must report the current state from Layer B, not the historical state from Layer A.

---

## Part 2: Agent Architecture

### 2.1 LangGraph Graph Structure

```
User Message
     │
     ▼
[Context Assembly Node]
  ← Retrieves fresh circuit context (Layer B)
  ← Loads conversation history (Layer A)
  ← Assembles compact AgentCircuitContext
     │
     ▼
[LLM Reasoning Node]
  ← Provider: Groq (primary) | watsonx | Ollama (dev)
  ← Tools bound via .bind_tools()
  ← System prompt: role, capabilities, constraints, context
     │
     ▼
[Tool Router] ─ END (if no tools called)
     │
     ├──► [Read Tool Executor]
     │      inspect_circuit, get_quantum_state,
     │      inspect_selected_qubit, inspect_bloch_sphere,
     │      get_measurement_probabilities,
     │      explain_gate_operation, explain_simulation_result
     │
     └──► [Response Synthesis Node] ← (after tool results)
                │
                ▼
            [Persist Conversation] → SQLite (Layer A)
                │
                ▼
            [WebSocket Broadcast] → Frontend
```

**Phase 5 additions** (not in Phase 4):
- Write Tool Executor (add_gate, remove_gate, etc.)
- Validation Node
- Human Approval Node
- State Mutation Service call

### 2.2 Agent Tools (Phase 4 — Read-Only)

All tools are decorated with `@tool` from `langchain_core.tools`. All tools interact with backend services; none directly manipulate frontend DOM or state.

#### 2.2.1 `inspect_circuit`

**Purpose:** Return a full structured summary of the current circuit.

**When called:** When the user asks "What does my circuit do?" or "Show me the current circuit."

**Input schema:**
```python
class InspectCircuitInput(BaseModel):
    circuit_id: str
    include_gate_details: bool = True
```

**Output schema:**
```python
class CircuitSummary(BaseModel):
    circuit_id: str
    circuit_version: int
    name: str
    num_qubits: int
    num_gates: int
    gate_sequence: list[str]      # e.g. ["H(q0)", "CNOT(q0→q1)"]
    controlled_gates: list[str]
    has_measurements: bool
    validation_status: str         # "valid" | "has_warnings" | "has_errors"
    validation_summary: list[str]
```

**State change:** None.  
**Confirmation required:** No.

#### 2.2.2 `get_circuit_version`

**Purpose:** Return only the circuit ID and current version number. Used for version conflict prevention before any action.

**Input:** `circuit_id: str`  
**Output:** `{circuit_id: str, version: int, name: str}`  
**State change:** None.

#### 2.2.3 `get_quantum_state`

**Purpose:** Return the current quantum state from the simulation engine.

**Critical rule:** This tool retrieves simulation results from the database. It never asks the LLM to calculate probabilities. If no simulation has been run, it triggers `simulate_circuit` first.

**Input schema:**
```python
class GetQuantumStateInput(BaseModel):
    circuit_id: str
    max_basis_states: int = 8   # limit for context efficiency
```

**Output schema:**
```python
class QuantumStateSummary(BaseModel):
    circuit_id: str
    circuit_version: int
    num_qubits: int
    top_basis_states: list[dict]   # [{basis, probability, amplitude}]
    is_entangled: bool
    entangled_pairs: list[list[str]]
    simulation_status: str
```

**State change:** May trigger simulation (read-only side effect).

#### 2.2.4 `inspect_selected_qubit`

**Purpose:** Return the state of a specific qubit (Bloch vector, purity, angles).

**Input:** `circuit_id: str, qubit_id: str`  
**Output:** `ReducedQubitState` (purity, bloch_vector, theta_deg, phi_deg, state_label, is_mixed)  
**State change:** None.

#### 2.2.5 `inspect_bloch_sphere`

**Purpose:** Return Bloch sphere coordinates for a qubit in human-readable form.

**Input:** `circuit_id: str, qubit_id: str`  
**Output:** `{qubit_id, x, y, z, theta_deg, phi_deg, purity, state_label, interpretation}`  
**State change:** None.

#### 2.2.6 `get_measurement_probabilities`

**Purpose:** Return measurement probabilities from simulation results.

**Input:** `circuit_id: str`  
**Output:** `{basis_states: [{label, probability, percentage}], total_states: int}`  
**State change:** None.

#### 2.2.7 `explain_gate_operation`

**Purpose:** Explain what a quantum gate does mathematically and physically.

**Input:** `gate_type: str, parameters: dict | None = None, context: str | None = None`  
**Output:** `{gate_name, matrix_repr, operation_description, example_effects, common_uses}`  
**Note:** This is an LLM-generated explanation. It must not contain specific numerical results about the user's current circuit (those come from tools 2.2.3–2.2.6).

#### 2.2.8 `explain_simulation_result`

**Purpose:** Generate a natural-language explanation of the current simulation results.

**Input:** `circuit_id: str, focus: str | None = None`  
**Output:** Natural-language explanation text.  
**Critical rule:** The explanation must be grounded in the actual simulation data retrieved via `get_quantum_state`. The LLM must not invent probability values.

#### 2.2.9 `validate_circuit`

**Purpose:** Run circuit validation and return issues.

**Input:** `circuit_id: str`  
**Output:** `ValidationResult` (is_valid, issues with severity/message/location)  
**State change:** None (validation is read-only).

#### 2.2.10 `simulate_circuit` (simulation trigger)

**Purpose:** Trigger a simulation run and return results.

**Input:** `circuit_id: str, circuit_version: int | None`  
**Output:** `MultiQubitSimResponse`  
**State change:** Yes — creates simulation result in DB. Frontend is notified via WebSocket.  
**Confirmation required:** No (simulation is non-destructive).

---

### 2.3 Agent Autonomy Model (Phase 4)

| Action | Requires Confirmation? | Allowed in Phase 4? |
|--------|----------------------|---------------------|
| Read circuit state | No | ✅ |
| Get quantum state | No | ✅ |
| Explain a gate | No | ✅ |
| Trigger simulation | No | ✅ |
| Run circuit validation | No | ✅ |
| Add gate | Yes | ❌ Phase 5 |
| Remove gate | Yes | ❌ Phase 5 |
| Replace gate | Yes | ❌ Phase 5 |
| Modify gate parameters | Yes | ❌ Phase 5 |
| Reset circuit | Yes | ❌ Phase 5 |

---

## Part 3: New Backend Modules

### 3.1 File Structure

```
backend/app/
├── core/
│   └── agent/
│       ├── __init__.py
│       ├── gateway.py         # LLMGateway — provider selection, retries, quota
│       ├── providers.py       # ProviderFactory — returns BaseChatModel
│       ├── graph.py           # LangGraph StateGraph definition
│       ├── context.py         # ContextAssembler — builds AgentCircuitContext
│       ├── tools.py           # All @tool functions (Phase 4: read-only)
│       ├── memory.py          # ConversationMemory — SQLite persistence
│       └── prompts.py         # System prompt templates
├── db/
│   └── migrations/versions/
│       └── 0003_phase4_agent.py   # New: conversation_messages table
├── api/
│   └── routers/
│       └── agent.py           # POST /agent/chat, GET /agent/history, DELETE /agent/history
│       └── settings.py        # GET /settings, PUT /settings/llm, POST /settings/llm/check
```

### 3.2 `gateway.py` — LLM Gateway

Responsibilities:
- Read `LLM_PROVIDER` from environment (default: `groq`)
- Instantiate the appropriate LangChain `BaseChatModel`
- Enforce per-user rate limits (counter in SQLite)
- Enforce global daily token budget (counter in SQLite)
- Retry with exponential back-off on 429 / 503
- Record usage metrics (tokens, latency, errors)
- Return `{"error": "quota_exceeded"}` or `{"error": "unavailable"}` when no provider is available

### 3.3 `providers.py` — Provider Factory

```python
LLM_PROVIDER options:
  "groq"      → ChatGroq(model=LLM_MODEL, api_key=GROQ_API_KEY, temperature=0)
  "watsonx"   → ChatWatsonx(model_id=LLM_MODEL, ...)  # via langchain-ibm
  "openrouter"→ ChatOpenAI(model=LLM_MODEL, base_url="https://openrouter.ai/api/v1", ...)
  "ollama"    → ChatOllama(model=LLM_MODEL, base_url=OLLAMA_BASE_URL)   # dev-only
```

The LangGraph agent receives only a `BaseChatModel`. It has no knowledge of which provider is active. Provider switching requires only a `.env` change.

### 3.4 `context.py` — Context Assembler

The context assembler is responsible for:
1. Loading the current circuit from the database.
2. Loading the latest simulation result.
3. Building a compact `AgentCircuitContext` text representation.
4. Staying within the configured token budget (default: 2,000 tokens for context).

Compact gate summary format:
```
Circuit: "Bell State" (v3) — 2 qubits, 2 gates
Gates: H(q0) → CNOT(q0→q1)
State: |00⟩=50.0% |11⟩=50.0% (entangled: q0⊗q1)
Validation: valid
```

For circuits with many gates, the assembler omits gate-by-gate detail and uses a summary:
```
Circuit: "Grover's Algorithm" (v7) — 4 qubits, 24 gates
Gates: [24 gates — use inspect_circuit tool for details]
State: simulation stale (run simulation for current state)
```

### 3.5 `memory.py` — Conversation Memory

```sql
CREATE TABLE conversation_messages (
    id          TEXT PRIMARY KEY,
    project_id  TEXT NOT NULL,
    circuit_id  TEXT NOT NULL,
    thread_id   TEXT NOT NULL,
    role        TEXT NOT NULL,  -- 'user' | 'assistant' | 'tool'
    content     TEXT,
    tool_name   TEXT,
    tool_input  TEXT,           -- JSON
    tool_output TEXT,           -- JSON
    is_summary  BOOLEAN DEFAULT 0,
    created_at  DATETIME NOT NULL
);
CREATE INDEX idx_conv_thread ON conversation_messages(thread_id, created_at);
```

---

## Part 4: New Frontend Components

### 4.1 `AgentChat.tsx`

The Agent tab in `BottomPanel` (currently a placeholder) becomes a functional chat panel:

```
┌─────────────────────────────────────────────────────┐
│  AI Agent                                   [Clear]  │
├─────────────────────────────────────────────────────┤
│  [MessageList]                                       │
│    User: Create a Bell state                         │
│    Agent: I found your circuit...                    │
│    ✓ inspect_circuit                                 │
│    ✓ validate_circuit                                │
│    ✓ get_quantum_state                               │
│    Agent: Your circuit is a Bell state...            │
├─────────────────────────────────────────────────────┤
│  [input]                              [Send ▶]       │
└─────────────────────────────────────────────────────┘
```

**Components:**
- `frontend/src/components/agent/AgentChat.tsx` — main chat container
- `frontend/src/components/agent/MessageList.tsx` — renders messages
- `frontend/src/components/agent/MessageBubble.tsx` — individual message
- `frontend/src/components/agent/ToolCallCard.tsx` — collapsed/expanded tool activity
- `frontend/src/components/agent/AgentInputBar.tsx` — text input + send button
- `frontend/src/store/agentStore.ts` — conversation state, loading, error

### 4.2 `SettingsPanel.tsx`

A settings modal accessible from TopNav:
- LLM provider display (read-only: shows current backend provider)
- Provider health check (`POST /api/v1/settings/llm/check`)
- Note: API keys are never shown or entered in the frontend

### 4.3 Updated `BottomPanel.tsx`

The "AI Agent (Phase 4)" tab becomes the `AgentChat` component.

---

## Part 5: API Endpoints

### 5.1 Agent Chat

**`POST /api/v1/agent/chat`**

Request:
```json
{
  "circuit_id": "...",
  "circuit_version": 3,
  "message": "What does my circuit do?",
  "thread_id": "circuit_{circuit_id}"
}
```

Response (streaming via SSE or single response):
```json
{
  "thread_id": "circuit_...",
  "response": "Your circuit creates a Bell state...",
  "tool_calls": [
    {
      "tool_name": "inspect_circuit",
      "input_summary": "circuit_id=...",
      "output_summary": "2 qubits, 2 gates: H(q0) → CNOT(q0→q1)"
    }
  ],
  "tokens_used": 1247
}
```

**`GET /api/v1/agent/history/{circuit_id}`**

Returns the last 20 conversation messages for the circuit's thread.

**`DELETE /api/v1/agent/history/{circuit_id}`**

Clears conversation history for the thread.

### 5.2 Settings

**`GET /api/v1/settings`**

Returns public (non-secret) application settings:
```json
{
  "llm_provider": "groq",
  "llm_model": "qwen/qwen3.8-27b",
  "agent_enabled": true,
  "auto_simulate_threshold": 5
}
```

**`POST /api/v1/settings/llm/check`**

Tests connectivity to the configured LLM provider. Returns:
```json
{
  "provider": "groq",
  "reachable": true,
  "model": "qwen/qwen3.8-27b",
  "latency_ms": 342
}
```

---

## Part 6: Security and Privacy

### 6.1 API Key Management

- All provider API keys are stored exclusively in server-side environment variables (`.env` file, deployment secrets).
- Keys are never returned in any API response.
- Keys are never logged (structured logging must redact key patterns).
- Frontend code contains no provider credentials.
- `.env` is in `.gitignore`. A `.env.example` file documents required variables without values.

### 6.2 Per-User Rate Limiting

- Track requests per `session_id` (cookie-based, not user-login-based in Phase 4).
- Default limit: 10 AI requests per user per hour.
- Default global limit: 50 AI requests per day (adjustable via settings).
- When limit exceeded: return `429` with the graceful degradation message.
- Rate limit counters stored in SQLite `agent_rate_limits` table.

### 6.3 Input Validation

- Maximum user message length: 2,000 characters.
- Strip control characters and null bytes.
- Validate `circuit_id` and `circuit_version` match the database before invoking the agent.

### 6.4 Prompt Injection Protection

- System prompt is static and not user-controllable.
- User input is never inserted into the system prompt directly.
- User input is passed as a `HumanMessage`, not concatenated into the system prompt string.
- Tool outputs are sanitized before inclusion in the message history.
- Maximum tool call chain: 5 tool calls per agent invocation (prevents infinite loops).
- Maximum agent execution steps: 10 (LangGraph `recursion_limit=10`).

### 6.5 Tool Permission Boundaries

Phase 4 tools are read-only. No tool in Phase 4 can:
- Modify circuit gates.
- Delete data.
- Access circuits belonging to other users.
- Call external services beyond the configured LLM provider.

### 6.6 Data Privacy

- Conversation messages are stored locally in SQLite.
- When using Groq: inference data is not retained by default; ZDR can be enabled on the Groq console.
- When using watsonx: data handling governed by IBM Cloud terms.
- When using Ollama (dev): data never leaves the local machine.
- Do not include personally identifiable information in circuit names or gate descriptions.

---

## Part 7: Testing Strategy

### 7.1 Unit Tests (pytest)

| Test | Description |
|------|-------------|
| `test_provider_factory` | ProviderFactory returns correct model instance for each provider env |
| `test_context_assembler_compact` | Bell state circuit produces expected compact summary |
| `test_context_assembler_no_simulation` | Stale simulation state is correctly indicated |
| `test_context_assembler_entangled` | Entanglement information included in context |
| `test_context_window_budget` | Large circuit summary stays within token budget |
| `test_conversation_memory_persist` | Messages are saved and retrieved from SQLite |
| `test_conversation_memory_clear` | Clear removes all messages for thread |
| `test_inspect_circuit_tool` | Returns correct circuit summary schema |
| `test_get_quantum_state_tool` | Returns simulation data, not LLM-generated values |
| `test_rate_limiter_per_user` | Exceeding per-user limit returns 429 |
| `test_rate_limiter_global` | Exceeding global daily limit returns graceful message |
| `test_quota_exhausted_message` | Returns correct UI message when no provider available |

### 7.2 Integration Tests (pytest + TestClient)

| Test | Description |
|------|-------------|
| `test_agent_chat_endpoint` | POST /agent/chat returns structured response |
| `test_agent_history_endpoint` | GET /agent/history returns messages |
| `test_agent_clear_history_endpoint` | DELETE /agent/history clears messages |
| `test_settings_endpoint` | GET /settings returns non-sensitive config |
| `test_provider_check_endpoint` | POST /settings/llm/check returns reachability status |

### 7.3 Agent Evaluation (10 Q&A Tests)

These tests require a live LLM connection. Run with `pytest -m agent_eval`:

| Prompt | Expected Behaviour |
|--------|-------------------|
| "What does my current circuit do?" | References actual gates, not invented description |
| "What is the probability of measuring \|00⟩?" | Returns value from simulation, not LLM guess |
| "Is my circuit entangled?" | Answers based on simulation result |
| "Explain what the Hadamard gate does" | Mathematically correct explanation |
| "What is the Bloch vector of q0?" | Returns coordinates from simulation |
| "How many qubits does my circuit have?" | Returns number from circuit, not guess |
| "What is the purity of qubit 1?" | Returns value from partial trace result |
| "Show me the state vector" | References actual amplitudes |
| "Are there any validation errors?" | Returns actual validation results |
| "What happens after the CNOT gate?" | Based on step simulation, not imagination |

**Evaluation criterion:** Agent must not assert any numerical quantum value not present in the simulation results. Any invented probability, amplitude, or Bloch coordinate is a test failure.

---

## Part 8: Implementation Sub-Tasks

### Sub-Task 4-A: Database Migration and Conversation Memory

**Objective:** Create the `conversation_messages` and `agent_rate_limits` tables and implement memory service.

**Files:**
- `backend/app/db/migrations/versions/0003_phase4_agent.py`
- `backend/app/core/agent/memory.py`
- `backend/app/db/repositories.py` (extend with agent message functions)

**Tests:**
- `tests/unit/test_conversation_memory.py`

**Acceptance criteria:**
- Messages persist across backend restart
- Thread isolation: circuit A messages do not appear in circuit B thread
- Clear history removes all messages for the thread

**Dependencies:** 3-D (DB schema pattern established)

---

### Sub-Task 4-B: LLM Gateway and Provider Factory

**Objective:** Implement the provider-independent LLM Gateway.

**Files:**
- `backend/app/core/agent/providers.py`
- `backend/app/core/agent/gateway.py`
- `backend/app/.env.example` (document all provider variables)

**Environment variables:**
```
LLM_PROVIDER=groq              # groq | watsonx | openrouter | ollama
LLM_MODEL=qwen/qwen3.8-27b
GROQ_API_KEY=                  # server-side only
WATSONX_API_KEY=               # server-side only
WATSONX_PROJECT_ID=            # server-side only  
WATSONX_URL=                   # server-side only
OLLAMA_BASE_URL=http://localhost:11434   # dev only
AGENT_MAX_REQUESTS_PER_USER_PER_HOUR=10
AGENT_MAX_REQUESTS_PER_DAY_GLOBAL=50
```

**Tests:**
- `tests/unit/test_provider_factory.py` — mock provider instances
- `tests/unit/test_gateway_rate_limiting.py`

**Acceptance criteria:**
- Switching `LLM_PROVIDER` env var changes provider without code changes
- API key never appears in any log output
- Rate limit exceeded returns correct HTTP 429

**Dependencies:** 4-A

---

### Sub-Task 4-C: Context Assembler

**Objective:** Implement the `ContextAssembler` that builds compact `AgentCircuitContext` from live DB state.

**Files:**
- `backend/app/core/agent/context.py`

**Tests:**
- `tests/unit/test_context_assembler.py` — 6 test cases covering Bell state, GHZ, empty circuit, stale simulation, circuit with validation errors, large circuit summary

**Acceptance criteria:**
- Context summary for a 2-qubit Bell state fits within 500 tokens
- Simulation data in context matches actual DB values
- Context explicitly marks simulation as "stale" when circuit has changed since last run

**Dependencies:** Phase 3 complete (simulation results in DB)

---

### Sub-Task 4-D: Agent Tools (Read-Only)

**Objective:** Implement all 10 Phase 4 agent tools.

**Files:**
- `backend/app/core/agent/tools.py`

**Tests:**
- `tests/unit/test_agent_tools.py` — one test per tool, using DB fixtures

**Acceptance criteria:**
- `get_quantum_state` returns values from simulation DB, not LLM-generated
- `inspect_circuit` returns schema-validated output
- Each tool handles missing circuit, missing simulation, and version mismatch

**Dependencies:** 4-C

---

### Sub-Task 4-E: LangGraph Agent Graph

**Objective:** Implement the LangGraph `StateGraph` with context assembly, reasoning, and tool execution.

**Files:**
- `backend/app/core/agent/graph.py`
- `backend/app/core/agent/prompts.py`

**LangGraph version:** 1.2.25 with `SqliteSaver` from `langgraph-checkpoint-sqlite==3.1.3`

**Agent system prompt structure:**
```
You are QubitLab's AI assistant, an expert quantum computing engineer.

You have access to the user's current quantum circuit and simulation results.

CIRCUIT CONTEXT:
{circuit_context}

CAPABILITIES:
- Answer questions about the circuit and simulation
- Explain quantum gates and operations
- Identify and explain validation issues
- Trigger simulations when needed

CONSTRAINTS:
- Never assert quantum numerical values (probabilities, amplitudes, Bloch vectors)
  that you have not retrieved from a tool
- Never claim a circuit contains gates not shown in the context
- Always use the current circuit_version: {circuit_version}
- If unsure about the circuit state, use the inspect_circuit tool
```

**Tests:**
- `tests/unit/test_agent_graph.py` — mock LLM responses, verify tool routing

**Acceptance criteria:**
- Agent calls `inspect_circuit` before answering structural questions
- Agent calls `get_quantum_state` before quoting probabilities
- Maximum 5 tool calls per invocation
- Agent does not invent quantum values

**Dependencies:** 4-B, 4-C, 4-D

---

### Sub-Task 4-F: REST Endpoints

**Objective:** Implement `/agent/chat`, `/agent/history`, and `/settings` endpoints.

**Files:**
- `backend/app/api/routers/agent.py`
- `backend/app/api/routers/settings.py`
- `backend/app/main.py` (register new routers)

**Tests:**
- `tests/integration/test_agent_api.py`
- `tests/integration/test_settings_api.py`

**Acceptance criteria:**
- `POST /agent/chat` returns valid structured response
- History endpoint returns messages in correct order
- Settings endpoint returns no API keys or sensitive data

**Dependencies:** 4-E

---

### Sub-Task 4-G: Frontend Agent UI

**Objective:** Implement the Agent chat panel and wire it to the backend.

**Files:**
- `frontend/src/components/agent/AgentChat.tsx`
- `frontend/src/components/agent/MessageList.tsx`
- `frontend/src/components/agent/MessageBubble.tsx`
- `frontend/src/components/agent/ToolCallCard.tsx`
- `frontend/src/components/agent/AgentInputBar.tsx`
- `frontend/src/store/agentStore.ts`
- `frontend/src/api/agentApi.ts`
- `frontend/src/types/agent.ts`
- Update `frontend/src/components/layout/BottomPanel.tsx`

**Acceptance criteria:**
- Agent tab is functional (not a placeholder)
- Tool calls are visible as collapsible items
- Error states are displayed gracefully
- Quota exhaustion shows the correct message
- Loading state shown while waiting for agent response
- TypeScript: 0 errors

**Dependencies:** 4-F

---

### Sub-Task 4-H: Settings Panel

**Objective:** Implement the settings modal showing current provider configuration and health check.

**Files:**
- `frontend/src/components/settings/SettingsPanel.tsx`
- Update `frontend/src/components/layout/TopNav.tsx`

**Acceptance criteria:**
- Displays current provider name and model
- Health check button shows latency
- No API keys displayed or requested in UI

**Dependencies:** 4-F, 4-G

---

### Sub-Task 4-I: Comprehensive Testing and Agent Evaluation

**Objective:** Write all unit tests, integration tests, and 10 Q&A evaluation tests.

**Files:**
- All `tests/unit/test_agent_*.py` files
- All `tests/integration/test_agent_*.py` files
- `tests/evaluation/test_agent_qa.py` (requires live LLM; marked `@pytest.mark.agent_eval`)

**Acceptance criteria:**
- All pytest tests pass (target: ≥ 170 total tests)
- Agent evaluation: 9/10 Q&A prompts pass factual accuracy check
- Zero new TypeScript errors
- Build passes

**Dependencies:** All previous 4-x tasks

---

### Sub-Task 4-J: Documentation

**Objective:** Write `PHASE_4_ARCHITECTURE.md` and update `ROADMAP.md`.

**Files:**
- `PHASE_4_ARCHITECTURE.md`
- Update relevant sections of `ROADMAP.md`

**Dependencies:** 4-I complete

---

## Part 9: Sub-Task Execution Order

```
4-A (Memory DB)
  │
  ▼
4-B (LLM Gateway)  ←── 4-A (rate limit tables)
  │
  ▼
4-C (Context Assembler)  ←── Phase 3 (simulation results)
  │
  ▼
4-D (Agent Tools)  ←── 4-B, 4-C
  │
  ▼
4-E (LangGraph Graph)  ←── 4-B, 4-C, 4-D
  │
  ▼
4-F (REST Endpoints)  ←── 4-E
  │
  ├──► 4-G (Frontend)  ←── 4-F
  │
  └──► 4-H (Settings UI)  ←── 4-F, 4-G
                │
                ▼
             4-I (Testing)  ←── all above
                │
                ▼
             4-J (Documentation)
```

---

## Part 10: Phase 4 Completion Criteria

- [ ] `POST /api/v1/agent/chat` returns accurate circuit explanations
- [ ] Agent never asserts quantum numerical values not from simulation
- [ ] API keys absent from all frontend code and browser requests
- [ ] Groq provider health check endpoint functional
- [ ] Conversation history persists and restores on page reload
- [ ] Quota exhaustion returns graceful UI message
- [ ] Rate limiting enforced per user and globally
- [ ] Ollama works for local development (documented in README)
- [ ] All pytest tests pass (≥ 170 total)
- [ ] 0 TypeScript errors
- [ ] Build passes

---

## Part 11: Risks and Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Groq free tier insufficient for public demo | High | Medium | Enforce strict rate limits; add clear quota message; plan for paid tier |
| `qwen/qwen3.8-27b` removed or rate-limited on Groq | Medium | High | Gateway supports fallback to `openai/gpt-oss-20b`; model is configurable |
| LangGraph API changes in future patch | Low | Medium | Pin exact versions; test on upgrade |
| Agent invents quantum values despite constraint | Medium | High | Agent evaluation tests; strict system prompt; tool routing enforced |
| SQLite checkpoint state corruption after crash | Low | Low | LangGraph checkpoint recovery; can clear and restart thread |
| Token budget exceeded for complex circuits | Medium | Low | Context assembler truncates; uses compact summary mode |
| watsonx Lite quota too small for any real use | High | Low | Acknowledged; watsonx is secondary fallback only |

---

## Part 12: Unresolved Questions Requiring Approval

1. **Groq free-tier public usage:** The 1,000 RPD / 200K TPD free limit is very constrained for a public application. What is the acceptable approach if the quota is exhausted in the first day?
   - Option A: Upgrade to Groq paid plan immediately (removes quota; pay-per-use)
   - Option B: Implement a waitlist or access key for the AI feature
   - Option C: Deploy the application publicly but disable the AI feature by default; enable per-request

2. **User session identity:** Rate limiting requires a user identifier. Phase 4 has no user authentication. Options:
   - Option A: Session cookie (anonymous; resets on browser clear)
   - Option B: IP-based rate limiting
   - Recommendation: Session cookie for Phase 4; defer user auth to Phase 6

3. **Agent response streaming:** Should the chat response stream token-by-token (SSE), or return as a single response after completion?
   - Streaming provides better UX but requires SSE on the frontend
   - Single response is simpler to implement
   - Recommendation: Single response for Phase 4; streaming in Phase 5

4. **Watsonx activation criteria:** Should watsonx be pre-configured as a secondary provider, or only enabled when Groq fails and watsonx credentials are explicitly provided?
   - Recommendation: Only activate watsonx when `WATSONX_API_KEY` is set in the environment

---

*This document requires explicit approval before Phase 4 implementation begins.*
