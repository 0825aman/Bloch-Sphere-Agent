# Phase 4 Architecture — Context-Aware Agentic AI Assistant

**Status:** Complete  
**Backend Tests:** 195 offline passing (`-m "not agent_eval"` — 147 Phase 1–3 + 48 new Phase 4) + 10/10 live-LLM `agent_eval` tests passing (`RUN_AGENT_EVAL=1`)  
**Frontend Tests:** 17 passing (13 Phase 1 + 4 Phase 4)  
**TypeScript errors:** 0  
**Build:** Passing  

---

## Overview

Phase 4 adds a **context-aware, read-only AI assistant** to QubitLab powered by LangGraph (`1.2.25`) and a server-side LLM Gateway (`providers.py` + `gateway.py`). Users can ask natural-language questions about their current quantum circuit, statevector, measurement probabilities, entanglement, Bloch sphere vectors, validation issues, and gate math without installing local software or configuring API keys on the client.

**Central design principle:** Qiskit (`simulate_circuit`) remains the sole mathematical source of truth. The LLM never computes quantum numbers independently — every probability, amplitude, purity, and Bloch coordinate comes from Qiskit simulation results retrieved via live context assembly or agent tools.

---

## 1. Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                             Frontend (React)                            │
│                                                                         │
│  TopNav ──► SettingsPanel (read-only provider info + /settings/llm/check)│
│                                                                         │
│  BottomPanel                                                            │
│    ├─ Validation                                                        │
│    ├─ State Inspector                                                   │
│    └─ AI Agent (AgentChat) ◄── agentStore ◄── agentApi.ts               │
│          ├─ MessageList (MessageBubble + ToolCallCard)                  │
│          └─ AgentInputBar (<= 2000 chars)                               │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ REST (credentials: include) + WS
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                           Backend (FastAPI)                             │
│                                                                         │
│  POST   /api/v1/agent/chat                  (sanitised, rate-limited)   │
│  GET    /api/v1/agent/history/{circuit_id}  (Layer A history)           │
│  DELETE /api/v1/agent/history/{circuit_id}  (clear thread history)      │
│  GET    /api/v1/settings                    (public config, no secrets) │
│  POST   /api/v1/settings/llm/check          (provider connectivity)     │
│  PUT    /api/v1/settings/simulation         (auto-simulate threshold)   │
│                                                                         │
│  LLMGateway + ProviderFactory                                           │
│    ├─ Per-user (10/hr) & global (50/day, 200K tok/day) SQLite quotas    │
│    ├─ Exponential backoff retries + secret redaction in logs            │
│    └─ Groq (primary) → watsonx (fallback) | OpenRouter | Ollama (dev)   │
│                                                                         │
│  QubitLabAgentGraph (LangGraph 1.2.25 StateGraph)                       │
│    ├─ Node: context_assembly  (Layer B live DB + Layer A history)       │
│    ├─ Node: reasoning         (BaseChatModel.bind_tools)                │
│    ├─ Node: tools             (10 read-only @tool functions, max 5/turn)│
│    └─ Node: synthesize        (budget-exhaustion synthesis)             │
│                                                                         │
│  Hybrid Memory (SQLite)                                                 │
│    ├─ Layer A: conversation_messages   (thread_id = circuit_{id})       │
│    ├─ Layer B: ContextAssembler        (circuits + simulation_results)  │
│    └─ Layer C: SqliteSaver checkpointer (langgraph-checkpoint-sqlite)   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Key Architectural Decisions Implemented

### 2.1 Server-Side LLM Gateway (`providers.py`, `gateway.py`)
- **Primary production provider:** Groq (`qwen/qwen3.8-27b` default via `langchain-groq==1.2.1`), with automatic intra-provider fallback to `openai/gpt-oss-20b` on Groq rate-limit/exhaustion.
- **Secondary fallback:** IBM watsonx.ai (`ibm/granite-4-h-small` default via `langchain-ibm==1.1.2`), activated automatically only when `WATSONX_API_KEY` and `WATSONX_PROJECT_ID` are set.
- **Optional adapter:** OpenRouter (`langchain-openai` pointed at `https://openrouter.ai/api/v1`).
- **Development-only:** Ollama (`langchain-ollama==1.2.0`), configurable via `LLM_PROVIDER=ollama`.
- **Zero-secret frontend:** API keys reside exclusively in backend environment variables (`backend/.env`), are never serialized by `/api/v1/settings`, and are scrubbed by `redact_secrets()` before any warning or error log is emitted.
- **Graceful degradation:** Rate-limit and provider exhaustion errors return HTTP `429` / `503` with a clear message in the chat banner; circuit editing and Qiskit simulation continue unaffected.

### 2.2 Hybrid Three-Layer Memory
| Layer | Implementation | Scope | Role |
|---|---|---|---|
| **A — Conversation** | `ConversationMemory` + `conversation_messages` table | `circuit_{circuit_id}` | Persists user, assistant, and tool activity records across reloads |
| **B — Circuit Context** | `ContextAssembler` | Always fresh from DB | Summarizes gates, qubits, validation status, and simulation results within a 2,000-token budget |
| **C — Execution** | `SqliteSaver` (`langgraph-checkpoint-sqlite==3.1.3`) | `circuit_{circuit_id}` | Persists LangGraph workflow state per node step (`recursion_limit=10`) |

### 2.3 Read-Only Agent Tools (10 Tools)
All Phase 4 tools live in `backend/app/core/agent/tools.py`:
1. `inspect_circuit`
2. `get_circuit_version`
3. `get_quantum_state`
4. `inspect_selected_qubit`
5. `inspect_bloch_sphere`
6. `get_measurement_probabilities`
7. `explain_gate_operation`
8. `explain_simulation_result`
9. `validate_circuit`
10. `simulate_circuit`

When `simulate_circuit` or `get_quantum_state` runs a fresh simulation during an agent turn, `/api/v1/agent/chat` broadcasts `simulation_completed` over `ws_manager` (`app/api/ws.py`) and returns `simulation_triggered: true` so the Bloch sphere and State Inspector sync immediately.

### 2.4 Prompt Injection & Input Hardening (`prompts.py`)
- Static `SYSTEM_PROMPT_TEMPLATE` never embeds raw user text; user messages are always passed as `HumanMessage`.
- `sanitize_user_message()` strips control characters/null bytes and enforces the 2,000-character limit.
- `sanitize_tool_output()` strips control characters and bounds tool response length before appending `ToolMessage`s.
- Tool call budget is capped at 5 per invocation (`agent_max_tool_calls=5`), with `recursion_limit=10` and `GraphRecursionError` fallback synthesis.

---

## 3. Files Added and Modified

### Backend
- `backend/app/config.py` — Phase 4 LLM provider, rate-limit, token-budget, and checkpoint settings
- `backend/.env.example` — Documented Groq, watsonx, OpenRouter, Ollama, and quota env vars
- `backend/requirements.txt` — Added LangGraph, LangChain provider adapters, `sqlite-vec`, `aiosqlite`, `pytest-asyncio`
- `backend/pyproject.toml` — Registered `agent_eval` marker and async test config
- `backend/app/db/models.py` — Added `ConversationMessageModel` and `AgentRateLimitModel`
- `backend/app/db/repositories.py` — Added conversation message CRUD and rate-limit/usage ledger functions
- `backend/app/db/migrations/versions/0003_phase4_agent.py` — Alembic migration for Phase 4 tables
- `backend/app/core/agent/memory.py` — `ConversationMemory` and `StoredConversationMessage`
- `backend/app/core/agent/providers.py` — `ProviderFactory`, `redact_secrets`, `check_connectivity`
- `backend/app/core/agent/gateway.py` — `LLMGateway` with sliding-window quotas, retries, and fallback
- `backend/app/core/agent/context.py` — `ContextAssembler` and `AgentCircuitContext`
- `backend/app/core/agent/tools.py` — 10 read-only `@tool` definitions
- `backend/app/core/agent/prompts.py` — Static prompt template and input/output sanitizers
- `backend/app/core/agent/graph.py` — `QubitLabAgentGraph` (`StateGraph`) and `run_agent_turn`
- `backend/app/core/agent/__init__.py` — Package exports
- `backend/app/api/routers/agent.py` — `/agent/chat`, `/agent/history/{circuit_id}` GET/DELETE
- `backend/app/api/routers/settings.py` — `/settings`, `/settings/llm/check`, `/settings/simulation`
- `backend/app/main.py` — Registered `agent` and `settings` routers; `/health` reports `phase: 4`

### Frontend
- `frontend/src/types/agent.ts` — TypeScript contracts for agent chat, history, settings, health check
- `frontend/src/api/agentApi.ts` — REST client with `credentials: 'include'` and `AgentApiError`
- `frontend/src/store/agentStore.ts` — Conversation state, optimistic messages, quota error handling
- `frontend/src/store/settingsStore.ts` — Public settings and LLM health-check store
- `frontend/src/components/agent/AgentChat.tsx` — Chat header, history loader, quota banner, input bar
- `frontend/src/components/agent/MessageList.tsx` — Scrollable turns, tool cards, starter prompts
- `frontend/src/components/agent/MessageBubble.tsx` — User and assistant bubbles
- `frontend/src/components/agent/ToolCallCard.tsx` — Collapsible tool execution inspector
- `frontend/src/components/agent/AgentInputBar.tsx` — Validated 2,000-character input bar
- `frontend/src/components/settings/SettingsPanel.tsx` — Read-only provider modal + health check
- `frontend/src/components/layout/BottomPanel.tsx` — Wired `AgentChat` into the `AI Agent` tab
- `frontend/src/components/layout/TopNav.tsx` — Added `Settings` button and `SettingsPanel` modal

---

## 4. Test Coverage

| Suite | File | Count | Notes |
|---|---|---|---|
| Backend unit | `tests/unit/test_conversation_memory.py` | 4 | Persistence, thread isolation, clear, LangChain formatting |
| Backend unit | `tests/unit/test_provider_factory.py` | 9 | Groq, Ollama, watsonx, OpenRouter, exclusions, secret redaction, connectivity |
| Backend unit | `tests/unit/test_gateway_rate_limiting.py` | 7 | Per-user hourly, global daily, token budget, retries, watsonx fallback, graceful errors |
| Backend unit | `tests/unit/test_context_assembler.py` | 6 | Bell, GHZ, empty, stale simulation, validation errors, token budget |
| Backend unit | `tests/unit/test_agent_tools.py` | 11 | All 10 tools + missing circuit / invalid qubit / version conflict |
| Backend unit | `tests/unit/test_agent_graph.py` | 5 | Tool routing, 5-call budget cap, prompt injection isolation, sanitization, Layer A persistence |
| Backend integration | `tests/integration/test_agent_api.py` | 3 | `/agent/chat`, `/agent/history` GET/DELETE, 404/409/422/429 |
| Backend integration | `tests/integration/test_settings_api.py` | 3 | `/settings` secret-free response, `/settings/llm/check`, `/health` phase 4 |
| Backend evaluation | `tests/evaluation/test_agent_qa.py` | 10 | Marked `@pytest.mark.agent_eval`; 10/10 passing against live Groq (`qwen/qwen3.8-27b` -> `openai/gpt-oss-20b`) + IBM watsonx.ai (`ibm/granite-4-h-small`) via `RUN_AGENT_EVAL=1` |
| Backend Phase 1–3 | Existing unit + integration suites | 147 | Unchanged, all passing |
| Frontend Vitest | `src/components/agent/AgentChat.test.tsx` + `src/utils/blochCoordinates.test.ts` | 17 | `AgentChat`, `ToolCallCard`, `SettingsPanel`, `blochCoordinates` |

---

## 5. Phase 5 Handoff

Phase 4 establishes the read-only LangGraph and Gateway foundation for Phase 5 (Agentic Circuit Editing & Debugging):
- `CircuitMutationService` already enforces version-checked circuit edits and SQLite history snapshots.
- `QubitLabAgentGraph` can be extended in Phase 5 with write tools (`add_gate`, `remove_gate`, `replace_gate`, etc.), a pre-mutation validation node, and LangGraph `interrupt()` human-approval checkpoints for destructive actions.
