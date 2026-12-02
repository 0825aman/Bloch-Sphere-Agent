# QubitLab Phase 5 Architecture

**Focus:** Agentic Interaction, Live Activity Monitoring, Human-in-the-Loop Approval, Semantic Version Diffing, Simulation Evidence, & Validated Exports.

---

## 1. End-to-End Architecture Overview

```
Browser (React + TypeScript + Zustand + Vite)
  ├── BottomPanel Tabs: Validation | State Inspector | AI Agent | Activity | Trace | History & Diff | Export
  ├── credentials: 'include' cookie session (POST /api/v1/settings/session)
  └── WebSocket /api/v1/simulation/ws/{circuit_id} & /api/v1/agent/ws/{circuit_id}
          ▲
          │  Live push + REST reconnect recovery
          ▼
FastAPI Backend (/api/v1/*)
  ├── dependencies.py         Session resolution & ownership guards (403 REST / 1008 WS)
  ├── routers/circuit.py      Paginated /versions, /compare, non-destructive /restore/{version}
  ├── routers/simulation.py   /run, /measure (persisted), /steps, /evidence (density matrices + staleness)
  ├── routers/agent.py        /chat, /activity, /executions, /approvals/{id}/approve|reject, /ws
  ├── routers/export.py       /circuit (QASM 2.0/3.0, JSON), /simulation (JSON/CSV), /report (MD/JSON)
  └── core/
        ├── circuit/diff.py      Semantic structural circuit diffing
        ├── circuit/exporter.py  Validated Qiskit QASM2/QASM3 + ASCII diagram + warnings
        ├── simulation/*         Exact statevector, <=3-qubit density matrix, 2x2 partial trace, Aer shots
        └── agent/tools.py       11 read-only + 9 ProposalStagingContext write tools (20 total)
```

---

## 2. Database Schema Extensions (`0004_phase5_agentic`)

- `projects.owner_session_id`, `circuits.owner_session_id`: nullable indexed ownership binding.
- `execution_runs.run_type`, `execution_runs.result_json`: persists sampled measurement runs alongside statevector/step runs.
- `agent_executions`: full Source Explorer record per turn (execution ID, thread/checkpoint ref, sanitized reasoning summary, workflow nodes, tool calls/durations, validation summary, start/end circuit versions, simulation ID).
- `agent_activity_events`: chronological per-turn timeline persisted in SQLite (`request_received`, `context_retrieved`, `version_checked`, `planning_started`, `planning_completed`, `tool_started`, `tool_completed`, `validation_completed`, `simulation_started`, `simulation_completed`, `approval_requested`, `approval_approved`, `approval_rejected`, `approval_invalidated`, `circuit_mutation_completed`, `response_generated`, `operation_failed`).
- `agent_approval_requests`: validated staged proposals (`base_version`, `proposed_circuit_json`, `diff_json`, `validation_json`, `consequences_json`, atomic status lifecycle `pending -> executing -> approved | rejected | invalidated | failed`).

Runtime compatibility columns are also checked automatically in `backend/app/db/database.py` via `_SQLITE_COMPAT_COLUMNS`.

---

## 3. Human-in-the-Loop Safety Guarantees

1. **Zero Silent Writes:** Agent write tools compose candidate mutations on an isolated circuit copy, run `CircuitValidator`, and compute semantic diffs without mutating `circuits`.
2. **Staleness Guard:** Both listing and approving check `circuit.version == approval.base_version`, returning `409 STALE_APPROVAL` and marking drifted proposals `invalidated`.
3. **Replay Immunity:** Approval transitions use a single conditional SQL update checking `status == 'pending'`, rejecting duplicate/concurrent approvals with `409 APPROVAL_ALREADY_RESOLVED`.
4. **Canonical Mutation Path:** Approved edits commit strictly through `CircuitMutationService.apply_prevalidated_circuit(..., actor="agent")` and trigger authoritative Qiskit auto-simulation when within `auto_simulate_threshold`.
5. **Privacy & Key Hygiene:** Private `<think>` reasoning tags and secret patterns are stripped prior to persistence, trace inspection, or WebSocket broadcast.

---

## 4. Deferred to Phase 6+

- Live 20-task Ollama model evaluation run and Playwright headless browser suite.
- Multi-user account authentication & external PostgreSQL deployment hardening.
