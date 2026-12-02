# QubitLab — API Design

> **Status:** Implemented (Phases 1–6 Complete — Includes Security, Health & Metrics Endpoints)  
> **Version:** 3.0 (Phase 6 API Sync)  
> **Date:** 2026-12-02

---

## Base URL

Development: `http://localhost:8000`  
Production: TBD (Render or other free-tier host)

All REST endpoints are prefixed with `/api/v1`.

---

## Authentication

Phase 1–5: Session-based via a session ID passed as a query parameter or header. No user authentication required.  
Phase 6+: Optional JWT-based authentication.

Header: `X-Session-ID: <uuid>`

---

## REST Endpoints

### Circuit

---

#### `POST /api/v1/circuit`

Create a new circuit.

**Request Body:**
```json
{
  "name": "My Circuit",
  "num_qubits": 2,
  "project_id": "uuid"
}
```

**Response `201`:**
```json
{
  "circuit_id": "uuid",
  "project_id": "uuid",
  "name": "My Circuit",
  "version": 1,
  "num_qubits": 2,
  "qubits": [
    { "id": "q0", "index": 0, "label": "q[0]", "initial_state": "|0>" },
    { "id": "q1", "index": 1, "label": "q[1]", "initial_state": "|0>" }
  ],
  "gates": [],
  "measurements": [],
  "created_at": "ISO8601"
}
```

---

#### `GET /api/v1/circuit/{circuit_id}`

Get the current circuit state.

**Response `200`:**
```json
{
  "circuit_id": "uuid",
  "version": 3,
  "name": "My Circuit",
  "num_qubits": 2,
  "qubits": [...],
  "gates": [...],
  "measurements": [],
  "updated_at": "ISO8601"
}
```

**Error `404`:**
```json
{ "error": "CIRCUIT_NOT_FOUND", "message": "Circuit not found" }
```

---

#### `PATCH /api/v1/circuit/{circuit_id}`

Update circuit metadata (name, description).

**Request Body:**
```json
{ "name": "Bell State Example" }
```

**Response `200`:** Updated circuit document.

---

#### `POST /api/v1/circuit/{circuit_id}/gates`

Add a gate to the circuit.

**Request Body:**
```json
{
  "gate_type": "H",
  "target_qubit": "q0",
  "control_qubit": null,
  "parameters": {},
  "step": 0,
  "circuit_version": 1
}
```

**Response `200`:**
```json
{
  "gate_id": "gate_uuid",
  "new_version": 2,
  "validation_warnings": []
}
```

**Error `409`:** Version conflict.
```json
{
  "error": "VERSION_CONFLICT",
  "message": "Circuit has been modified. Current version: 3, submitted version: 1.",
  "current_version": 3
}
```

**Error `422`:** Validation error.
```json
{
  "error": "VALIDATION_ERROR",
  "message": "Qubit 'q5' does not exist in a 2-qubit circuit.",
  "error_code": "INVALID_QUBIT_REFERENCE"
}
```

---

#### `DELETE /api/v1/circuit/{circuit_id}/gates/{gate_id}`

Remove a gate.

**Request Body:**
```json
{ "circuit_version": 2 }
```

**Response `200`:**
```json
{ "new_version": 3, "removed_gate_type": "H" }
```

---

#### `PUT /api/v1/circuit/{circuit_id}/gates/{gate_id}`

Replace or update a gate.

**Request Body:**
```json
{
  "gate_type": "S",
  "parameters": {},
  "circuit_version": 3
}
```

**Response `200`:**
```json
{ "gate_id": "new_gate_uuid", "new_version": 4 }
```

---

#### `POST /api/v1/circuit/{circuit_id}/qubits`

Add a qubit to the circuit.

**Request Body:**
```json
{
  "label": "ancilla",
  "initial_state": "|0>",
  "circuit_version": 4
}
```

**Response `200`:**
```json
{ "qubit_id": "q2", "new_version": 5 }
```

---

#### `DELETE /api/v1/circuit/{circuit_id}/qubits/{qubit_id}`

Remove a qubit and all its gates.

**Request Body:**
```json
{ "circuit_version": 5 }
```

**Response `200`:**
```json
{ "new_version": 6, "removed_gates": ["gate_uuid_1"] }
```

---

#### `POST /api/v1/circuit/{circuit_id}/undo`

Undo the last circuit mutation. Loads the previous snapshot from SQLite `circuit_history`.

**Response `200`:** Previous circuit state.

---

#### `POST /api/v1/circuit/{circuit_id}/redo`

Redo a previously undone mutation.

**Response `200`:** Restored circuit state.

---

#### `GET /api/v1/circuit/{circuit_id}/history`

Get circuit mutation history from SQLite.

**Response `200`:**
```json
{
  "history": [
    {
      "version": 2,
      "action": "add_gate",
      "actor": "user",
      "summary": "Added H gate to q[0]",
      "timestamp": "ISO8601"
    }
  ]
}
```

---

### Project (Phase 1)

---

#### `POST /api/v1/projects`

Create a new project.

**Request Body:**
```json
{ "name": "My Quantum Project" }
```

**Response `201`:**
```json
{ "project_id": "uuid", "name": "My Quantum Project", "created_at": "ISO8601" }
```

---

#### `GET /api/v1/projects`

List all projects.

**Response `200`:**
```json
{ "projects": [{ "project_id": "uuid", "name": "...", "updated_at": "ISO8601" }] }
```

---

#### `GET /api/v1/projects/{project_id}/circuits`

List circuits within a project.

**Response `200`:**
```json
{ "circuits": [{ "circuit_id": "uuid", "name": "...", "version": 3, "num_qubits": 2 }] }
```

---

### Circuit Validation

---

#### `POST /api/v1/circuit/{circuit_id}/validate`

Run the circuit validator.

**Response `200`:**
```json
{
  "is_valid": true,
  "circuit_version": 4,
  "errors": [],
  "warnings": [
    {
      "code": "ADJACENT_INVERSE_GATES",
      "severity": "warning",
      "gate_ids": ["g1", "g2"],
      "message": "Adjacent S and S† gates cancel each other out."
    }
  ]
}
```

---

### Simulation

---

#### `POST /api/v1/simulation/{circuit_id}/run`

Execute the circuit simulation.

**Request Body:**
```json
{
  "circuit_version": 4,
  "shots": null
}
```

`shots: null` runs exact statevector simulation. `shots: 1024` runs sampling simulation.

**Response `200`:**
```json
{
  "circuit_version": 4,
  "simulation_id": "uuid",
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
  "simulated_at": "ISO8601"
}
```

**Error `422`:** Invalid circuit (structural errors present).  
**Error `500`:** Simulation engine error.

---

#### `GET /api/v1/simulation/{circuit_id}/latest`

Get the latest simulation result for a circuit (loaded from SQLite).

**Response `200`:** Same schema as `/run` response, plus `is_stale: boolean`.

---

#### `POST /api/v1/simulation/{circuit_id}/reset`

Clear the current simulation state.

**Response `200`:**
```json
{ "success": true }
```

---

### Settings

---

#### `GET /api/v1/settings`

Get current application settings (excluding secret key values).

**Response `200`:**
```json
{
  "llm_provider": "ollama",
  "llm_model": "llama3.2",
  "ollama_base_url": "http://localhost:11434",
  "auto_simulate_threshold": 5,
  "available_providers": ["ollama", "openai", "groq", "gemini", "watsonx"],
  "configured_providers": ["ollama"]
}
```

---

#### `PUT /api/v1/settings/llm`

Update LLM provider configuration. Keys are stored server-side only.

**Request Body:**
```json
{
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "api_key": "gsk_..."
}
```

**Response `200`:**
```json
{
  "provider": "groq",
  "model": "llama-3.3-70b-versatile",
  "status": "configured"
}
```

---

#### `POST /api/v1/settings/llm/check`

Check if the configured LLM provider is reachable.

**Response `200`:**
```json
{
  "provider": "ollama",
  "reachable": true,
  "model_available": true,
  "message": "Ollama is running and llama3.2 is available."
}
```

**Response `200` (not reachable):**
```json
{
  "provider": "ollama",
  "reachable": false,
  "model_available": false,
  "message": "Cannot reach Ollama at http://localhost:11434. Ensure Ollama is running."
}
```

---

#### `PUT /api/v1/settings/simulation`

Update simulation settings.

**Request Body:**
```json
{ "auto_simulate_threshold": 5 }
```

**Response `200`:** Updated settings.

---

### Agent

---

#### `POST /api/v1/agent/chat`

Send a message to the agent.

**Request Body:**
```json
{
  "session_id": "uuid",
  "circuit_id": "uuid",
  "message": "Create a Bell state.",
  "selected_qubit": null,
  "selected_gate": null
}
```

**Response `200`:**
```json
{
  "response": "I have created a Bell state circuit. Here is what happened: ...",
  "tool_calls": [
    { "tool": "add_gate", "args": { "gate_type": "H", "target_qubit": "q0" }, "result_summary": "Added H gate" },
    { "tool": "add_gate", "args": { "gate_type": "CNOT", "target_qubit": "q1", "control_qubit": "q0" }, "result_summary": "Added CNOT gate" },
    { "tool": "simulate_circuit", "args": {}, "result_summary": "Simulation complete" }
  ],
  "circuit_modified": true,
  "new_circuit_version": 3,
  "requires_confirmation": null
}
```

**When confirmation is required:**
```json
{
  "response": "I would like to remove the H gate on q[0]. This will remove its dependent CNOT gate as well. Shall I proceed?",
  "tool_calls": [],
  "circuit_modified": false,
  "requires_confirmation": {
    "action": "remove_gate",
    "details": "Remove H gate and dependent CNOT",
    "confirmation_token": "confirm_uuid"
  }
}
```

---

#### `POST /api/v1/agent/confirm`

Confirm or cancel a pending agent action.

**Request Body:**
```json
{
  "confirmation_token": "confirm_uuid",
  "confirmed": true
}
```

**Response `200`:**
```json
{
  "response": "Done. I have removed the H and CNOT gates.",
  "circuit_modified": true,
  "new_circuit_version": 4
}
```

---

#### `GET /api/v1/agent/history/{session_id}`

Get conversation history for a session (from SQLite).

**Response `200`:**
```json
{
  "session_id": "uuid",
  "messages": [
    { "role": "user", "content": "Create a Bell state.", "timestamp": "ISO8601" },
    { "role": "assistant", "content": "I have created...", "timestamp": "ISO8601" }
  ]
}
```

---

## WebSocket Events

### Connection

`ws://localhost:8000/ws/{session_id}`

---

### Events (Server → Client)

All events have the structure:
```json
{
  "event": "event_name",
  "data": { "..." : "..." },
  "timestamp": "ISO8601"
}
```

---

#### `circuit_updated`

Sent whenever the canonical circuit state changes (including after SQLite persistence confirms the write).

```json
{
  "event": "circuit_updated",
  "data": {
    "circuit_id": "uuid",
    "version": 4,
    "circuit": { "..." : "..." }
  }
}
```

---

#### `simulation_complete`

Sent when a simulation finishes and results are persisted to SQLite.

```json
{
  "event": "simulation_complete",
  "data": {
    "circuit_version": 4,
    "simulation_result": { "..." : "..." }
  }
}
```

---

#### `simulation_stale`

Sent when the circuit is modified and the previous simulation result is no longer valid.

```json
{
  "event": "simulation_stale",
  "data": {
    "circuit_version": 4
  }
}
```

---

#### `agent_tool_called`

Sent when the agent calls a tool (for display in the ToolActivityLog).

```json
{
  "event": "agent_tool_called",
  "data": {
    "tool": "add_gate",
    "args": { "gate_type": "H", "target_qubit": "q0" },
    "status": "executing | success | error"
  }
}
```

---

#### `validation_result`

Sent when circuit validation runs.

```json
{
  "event": "validation_result",
  "data": {
    "circuit_version": 4,
    "is_valid": true,
    "errors": [],
    "warnings": [{ "..." : "..." }]
  }
}
```

---

#### `llm_provider_changed`

Sent when the LLM provider is reconfigured via settings.

```json
{
  "event": "llm_provider_changed",
  "data": {
    "provider": "groq",
    "model": "llama-3.3-70b-versatile",
    "reachable": true
  }
}
```

---

## Standard Error Response

All errors follow this structure:

```json
{
  "error": "ERROR_CODE",
  "message": "Human-readable error message",
  "detail": { "..." : "..." }
}
```

| HTTP Code | Meaning |
|-----------|---------|
| 200 | Success |
| 201 | Created |
| 400 | Bad request (malformed body) |
| 404 | Resource not found |
| 409 | Version conflict |
| 422 | Validation error |
| 403 | Session ownership forbidden |
| 429 | Quota / rate limit exceeded |
| 500 | Internal server error |
| 503 | Simulation engine unavailable |
| 503 | LLM provider unavailable |

---

## Phase 5 Implemented Endpoints & WebSocket Events

### Session & Ownership
- `POST /api/v1/settings/session` & `GET /api/v1/settings/session` — issues/echoes HttpOnly `qubitlab_session_id` cookie (`{"session_id", "authenticated"}`). Owned projects, circuits, agent executions, approvals, exports, and WebSockets enforce matching `X-Session-ID` or cookie (`403` / WS `1008` on mismatch).

### Circuit Versioning, Comparison & Non-Destructive Restore
- `GET /api/v1/circuit/{circuit_id}/versions?limit=25&offset=0` — paginated mutation entries with per-mutation `diff_summary` and `available_versions`.
- `GET /api/v1/circuit/{circuit_id}/compare?from_version=1&to_version=3` — semantic structural diff (added/removed/modified gates, parameter deltas, control-target wiring, qubit config changes).
- `POST /api/v1/circuit/{circuit_id}/restore/{target_version}?circuit_version=...` — validates target snapshot and creates new head version `current + 1` (`RESTORE_VERSION`).

### Simulation Evidence
- `GET /api/v1/simulation/{circuit_id}/evidence` — combined authoritative statevector (`SimulationResult`, including full `density_matrix` up to 3 qubits and 2x2 per-qubit reduced matrices), persisted `MeasurementResult`, accurate `is_statevector_stale` / `is_measurement_stale`, and explicit provenance map.

### Agent Activity, Approvals & Execution Traceability
- `GET /api/v1/agent/activity/{circuit_id}?execution_id=&limit=100&offset=0` — chronological persisted `AgentActivityEvent` feed.
- `GET /api/v1/agent/executions/{circuit_id}` & `GET /api/v1/agent/executions/detail/{execution_id}` — Source Explorer execution trace (nodes, sanitized tool calls/durations, sanitized reasoning summary, version delta, simulation ref, checkpoint ref; secrets and `<think>` blocks redacted).
- `GET /api/v1/agent/approvals/{circuit_id}?status=` — lists pending/resolved human approval requests, automatically invalidating stale pending proposals when circuit version changed.
- `POST /api/v1/agent/approvals/{approval_id}/approve` — atomic claim + version check (`409 STALE_APPROVAL` / `APPROVAL_ALREADY_RESOLVED`) + validated commit via `CircuitMutationService(..., actor="agent")` + Qiskit auto-simulation + WebSocket sync.
- `POST /api/v1/agent/approvals/{approval_id}/reject` — atomically transitions to `rejected` without modifying circuit state.
- `WS /api/v1/agent/ws/{circuit_id}` & `WS /api/v1/simulation/ws/{circuit_id}` — stream `simulation_started`, `simulation_completed`, `simulation_failed`, `step_result`, `measurement_result`, `circuit_updated`, `agent_activity`, `approval_requested`, `approval_resolved`, and `agent_snapshot`.

### Exports & Reports
- `GET /api/v1/export/{circuit_id}/circuit?format=openqasm2|openqasm3|json&download=false`
- `GET /api/v1/export/{circuit_id}/simulation?format=json|csv&download=false`
- `GET /api/v1/export/{circuit_id}/report?format=markdown|json&download=false` (includes ASCII diagram via Qiskit and explicit conversion/limitation warnings).

---

## Phase 6 Hardening, Observability & Session Endpoints

### Health & Runtime Telemetry
- `GET /health` — returns `200 {"status": "ok", "phase": 6, "version": "0.2.0"}`.
- `GET /health/live` — lightweight liveness probe (`200 {"status": "live"}`).
- `GET /health/ready` — verifies SQLite/PostgreSQL connectivity (`SELECT 1`) and Qiskit circuit instantiation (`200 {"status": "ready", "checks": {...}}` or `503 {"status": "degraded", "checks": {...}}`).
- `GET /api/v1/metrics` — returns JSON process/workload metrics (`uptime_seconds`, `http`, `simulation`, `agent`, `realtime`, `database`, `process` RSS/CPU/threads).

### Session Revocation & Configured Resource Limits
- `POST /api/v1/settings/session/revoke` — sets `revoked_at` on the active server session record and clears `qubitlab_session_id` cookie (`401 SESSION_REVOKED` / WebSocket `1008` enforced afterward).
- `GET /api/v1/settings/simulation` — returns public resource bounds (`max_circuit_qubits`, `max_circuit_gates`, `max_simulation_memory_mb`, `max_simulation_shots`, `max_concurrent_simulations`, `simulation_timeout_seconds`, `auto_simulate_threshold`, `simulation_debounce_ms`).

### Middleware & Resource-Limit Errors
Every HTTP response carries `X-Request-ID`, `X-Response-Time-Ms`, and OWASP headers (`CSP`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, `HSTS` in prod):
- `401 Unauthorized` (`SESSION_REVOKED` / `SESSION_EXPIRED`)
- `413 Payload Too Large` (`PAYLOAD_TOO_LARGE` when body exceeds `MAX_REQUEST_BODY_BYTES`)
- `422 Unprocessable Entity` (`QUBIT_LIMIT_EXCEEDED`, `GATE_LIMIT_EXCEEDED`, `MEMORY_LIMIT_EXCEEDED`, `SHOT_LIMIT_EXCEEDED`)
- `429 Too Many Requests` (`RATE_LIMITED` with `Retry-After`, or `CONCURRENCY_LIMIT_EXCEEDED`)
- `504 Gateway Timeout` (`SIMULATION_TIMEOUT` when Qiskit execution exceeds `SIMULATION_TIMEOUT_SECONDS`)
