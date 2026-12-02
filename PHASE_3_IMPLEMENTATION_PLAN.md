# QubitLab — Phase 3 Implementation Plan
## Quantum Simulation Engine, State Management & Real-Time Visualization Synchronization

**Status:** Planning — awaiting approval  
**Authored:** 2026-12-02  
**Phase 2 baseline:** 106 tests passing, 0 TypeScript errors, full circuit editor operational

---

## Top-Level Overview

Phase 3 transforms QubitLab from a visual circuit editor into a mathematically accurate quantum simulation environment. Every component of the UI — the circuit editor, Bloch sphere, state inspector, measurement panel — will be driven by authoritative simulation data computed by Qiskit Aer on the backend. No simulation values are ever computed on the frontend or by an LLM.

**Scope:**
- Full multi-qubit statevector simulation (Qiskit Aer)
- Partial trace and reduced density matrix computation per qubit
- Per-qubit Bloch sphere visualization from reduced states
- Quantum state inspector panel (statevector, amplitudes, probabilities)
- Measurement probability visualization
- Entanglement detection and indicator
- WebSocket hub for real-time simulation result delivery
- Auto-simulation policy (≤5 qubits, debounced 500ms, valid circuits only)
- Step-by-step execution with state snapshots at each step
- Simulation result persistence in SQLite
- Circuit version conflict protection

**Out of scope for Phase 3:**
- LangGraph agent (Phase 4)
- Agent circuit modification tools (Phase 5)
- Multi-shot measurement sampling (can be added in Phase 5)
- PostgreSQL migration (Phase 6)
- pgvector / documentation retrieval (Phase 6)

---

## Phase 1 & Phase 2 Dependency Assessment

### Phase 1 — Complete ✅

| Component | File | Status |
|-----------|------|--------|
| Qiskit single-qubit simulation engine | `backend/app/core/simulation/engine.py` | ✅ Working, tested |
| Bloch vector math from statevector/density matrix | `backend/app/core/simulation/bloch.py` | ✅ Working, tested |
| Pydantic result models incl. `SimulationResult` stub | `backend/app/core/simulation/results.py` | ✅ Schema exists; `statevector`, `per_qubit`, `entanglement_info` fields defined but not populated |
| Single-qubit simulation endpoint | `backend/app/api/routers/simulation.py` | ✅ POST /simulation/single-qubit |
| Three.js Bloch sphere renderer | `frontend/src/components/bloch/BlochSphereRenderer.tsx` | ✅ Working |
| Bloch sphere controls panel | `frontend/src/components/bloch/BlochSpherePanel.tsx` | ✅ Working (single-qubit only) |
| Simulation Zustand store | `frontend/src/store/simulationStore.ts` | ✅ Single-qubit only |

### Phase 2 — Complete ✅

| Component | File | Status |
|-----------|------|--------|
| Circuit Pydantic model (gates, qubits, measurements) | `backend/app/core/circuit/models.py` | ✅ All gate types including CNOT, CZ, SWAP, CCX, Measure, I, Barrier |
| Circuit mutation service | `backend/app/core/circuit/mutations.py` | ✅ Full CRUD with versioning |
| Circuit validator | `backend/app/core/circuit/validator.py` | ✅ 9 error codes, 1 warning |
| Circuit REST endpoints | `backend/app/api/routers/circuit.py` | ✅ 13 endpoints |
| `SimulationResultModel` ORM + repository functions | `backend/app/db/models.py`, `repositories.py` | ✅ Schema exists; `save_simulation_result()`, `get_latest_simulation()` ready |
| React Flow circuit editor | `frontend/src/components/circuit/CircuitEditor.tsx` | ✅ Drag-drop, move, delete |
| Zustand circuit store | `frontend/src/store/circuitStore.ts` | ✅ All mutations |
| Zustand UI store | `frontend/src/store/uiStore.ts` | ✅ Selection, panel state |
| Circuit API client | `frontend/src/api/circuitApi.ts` | ✅ All endpoints |
| Validation panel | `frontend/src/components/circuit/ValidationPanel.tsx` | ✅ Error/warning display |

### Phase 3 Prerequisites — All Met ✅

The Phase 2 architecture document explicitly listed:

- ✅ `CircuitMutationService` provides validated circuit structure for Qiskit
- ✅ `Circuit.gates` has `controls` and `targets` for multi-qubit gates
- ✅ `GET /circuit/{id}` endpoint returns full circuit JSON
- ✅ `SimulationResultModel` ORM and `save_simulation_result()` exist

**Critical version note:** `requirements.txt` lists `qiskit==1.1.2`, but the installed venv has `qiskit==2.6.2` and `qiskit-aer==0.18.4`. All 93 tests pass on the installed versions. The plan uses the **installed** versions as the operational baseline. `requirements.txt` must be updated to reflect reality as part of Milestone 3-A.

**Key observation — `SimulationResult` is a stub:** The `statevector`, `per_qubit`, and `entanglement_info` fields exist in `results.py` but are **never populated**. The only working simulation path is `simulate_single_qubit()`. Phase 3 completes this.

---

## Sub-Tasks

---

### Sub-Task 3-A: Qiskit Version Alignment & Multi-Qubit Engine Foundation

**Status:** `[ ] pending`

**Intent:**  
Establish the correct Qiskit 2.x API baseline, update `requirements.txt`, and build `simulate_circuit()` — the core function that translates a `Circuit` Pydantic model into a Qiskit `QuantumCircuit`, executes it with Qiskit Aer's statevector simulator, and returns a fully populated `SimulationResult`.

This is the mathematical foundation of Phase 3. Everything else depends on it.

**Expected Outcomes:**
- `requirements.txt` reflects installed Qiskit 2.6.2 and Qiskit Aer 0.18.4
- `engine.py` has `simulate_circuit(circuit: Circuit) -> SimulationResult` function
- `bloch.py` has `partial_trace_qubit(statevector, qubit_index, num_qubits) -> np.ndarray` returning a 2×2 density matrix
- `bloch.py` extended: `bloch_from_density_matrix()` already exists and can be reused
- Bell state circuit produces statevector `[0.707, 0, 0, 0.707]` (or `[1/√2, 0, 0, 1/√2]`)
- Both qubits in Bell state have Bloch vector approximately `(0, 0, 0)`
- 29 existing simulation engine tests continue to pass

**Todo List:**
1. Update `requirements.txt`: `qiskit==2.6.2`, `qiskit-aer==0.18.4`
2. In `engine.py`, add `_circuit_to_qiskit(circuit: Circuit) -> QuantumCircuit`:
   - Translate `Circuit` Pydantic model to Qiskit `QuantumCircuit`
   - Map `Gate.type` → Qiskit gate method using match/case
   - Respect `Gate.targets` and `Gate.controls` qubit ordering
   - Apply `GateParameter.theta` for RX/RY/RZ; use `Gate.parameters.phi` and `.lam` for U gate if needed
   - Add Barrier gates as barriers
   - Add Measure gates to classical register
   - Handle initial states other than |0⟩ by applying X gates for `|1>` qubits
3. In `engine.py`, add `simulate_circuit(circuit: Circuit) -> SimulationResult`:
   - Build Qiskit circuit via `_circuit_to_qiskit()`
   - Use `Statevector.from_instruction(qc)` for statevector simulation (no measurement collapse)
   - For circuits with Measure gates: also run shots-based simulation via `AerSimulator` to get counts
   - Extract full statevector array `sv_array` (shape `[2^n]`, complex)
   - Build `List[BasisStateAmplitude]` from sv_array with basis labels in big-endian qubit order
   - For each qubit: compute reduced density matrix via `partial_trace_qubit()`, then `bloch_from_density_matrix()`, then `reduced_qubit_state()`
   - Build `EntanglementInfo`: detect entanglement by checking if any qubit's purity < 0.9999
   - Return fully populated `SimulationResult`
4. In `bloch.py`, add `partial_trace_qubit(sv: np.ndarray, qubit_index: int, num_qubits: int) -> np.ndarray`:
   - Reshape statevector to `[2]*num_qubits`
   - Trace out all qubits except `qubit_index`
   - Return 2×2 reduced density matrix
5. Write `backend/tests/unit/test_multi_qubit_engine.py` with these tests:
   - Bell state: `H(q0) + CNOT(q0→q1)` from `|00⟩` → statevector `[1/√2, 0, 0, 1/√2]`
   - Bell state: both qubits Bloch vector ≈ `(0, 0, 0)`
   - Bell state: `P(00)=0.5`, `P(11)=0.5`, `P(01)=0`, `P(10)=0`
   - Product state `H(q0)`: qubit q0 is pure `|+⟩`, qubit q1 remains `|0⟩`
   - `partial_trace_qubit` on product state returns correct individual density matrix
   - SWAP gate: exchanges states of two qubits
   - 3-qubit GHZ state: statevector `[1/√2, 0, 0, 0, 0, 0, 0, 1/√2]`
   - `circuit_version` is recorded in `SimulationResult`

**Relevant Context:**
- `backend/app/core/simulation/engine.py` — extend with new functions; keep `simulate_single_qubit()` unchanged
- `backend/app/core/simulation/bloch.py` — `bloch_from_density_matrix()` already implemented; add `partial_trace_qubit()`
- `backend/app/core/simulation/results.py` — `SimulationResult`, `BasisStateAmplitude`, `ReducedQubitState`, `EntanglementInfo` schemas already exist; just populate them
- `backend/app/core/circuit/models.py` — `Circuit`, `Gate`, `GateType`, `GateParameter`, `Qubit`, `InitialState` all defined
- Qiskit 2.x API: `Statevector.from_instruction(qc)` or `Statevector(qc)` for statevector simulation; `AerSimulator().run(transpile(qc, sim))` for shots-based

**Qubit ordering convention — CRITICAL:**  
Qiskit uses little-endian qubit ordering (q0 is least significant bit). The `BasisStateAmplitude.basis` label must document the convention explicitly and be consistent with the frontend state inspector. The plan adopts **big-endian display convention** (q0 leftmost in basis string `|q0 q1 ... qn-1⟩`) while storing amplitudes in Qiskit's native little-endian index order. The `BasisStateAmplitude.basis` field will store the big-endian string representation.

---

### Sub-Task 3-B: Simulation REST Endpoint & WebSocket Hub

**Status:** `[ ] pending`

**Intent:**  
Expose the new multi-qubit simulation engine via a REST endpoint (`POST /simulation/run`) and establish the WebSocket infrastructure that pushes simulation results to all connected frontend clients in real time. This enables the auto-simulation and manual Run workflows.

**Expected Outcomes:**
- `POST /api/v1/simulation/run` accepts `{circuit_id, circuit_version}` and returns `SimulationResult`
- `GET /api/v1/simulation/{circuit_id}/latest` returns the most recent result
- `GET /api/v1/simulation/{circuit_id}/status` returns current execution status
- WebSocket endpoint `WS /ws/simulation/{circuit_id}` delivers `simulation_complete` and `simulation_error` events
- Simulation result persisted to `simulation_results` table via `save_simulation_result()`
- Version conflict: if `circuit_version` in request differs from stored circuit version, return HTTP 409
- Stale detection: `SimulationResult.is_stale = True` when circuit version advances past the simulation's version
- All 93 existing tests continue to pass

**Todo List:**
1. Create `backend/app/core/simulation/executor.py`:
   - `SimulationExecutor` class with `run(circuit_id: str, circuit_version: int, db: Session) -> SimulationResult`
   - Load circuit from DB via `repositories.get_circuit()`
   - Verify `circuit.version == circuit_version` (409 on mismatch)
   - Call `simulate_circuit(circuit)` from `engine.py`
   - Call `repositories.save_simulation_result()` to persist
   - Return `SimulationResult`
2. Create `backend/app/api/ws.py` — WebSocket hub:
   - `ConnectionManager` class with `connect()`, `disconnect()`, `broadcast_to_circuit(circuit_id, payload)`
   - Uses FastAPI `WebSocket`
   - Per-circuit subscription model: clients subscribe to a circuit ID
   - Manager is a module-level singleton (no Redis needed in Phase 3)
3. Add WebSocket endpoint `WS /ws/simulation/{circuit_id}` to `simulation.py` router
4. Add `POST /api/v1/simulation/run` endpoint:
   - Request: `{circuit_id: str, circuit_version: int}`
   - Calls `SimulationExecutor.run()`
   - After success: broadcasts `simulation_complete` event via WebSocket hub
   - On failure: broadcasts `simulation_error` event
   - Response: `SimulationResult`
5. Add `GET /api/v1/simulation/{circuit_id}/latest` endpoint:
   - Returns latest `SimulationResult` for a circuit
   - If no simulation exists: HTTP 404
   - Marks `is_stale=True` if stored `circuit_version` < current circuit version
6. Add `GET /api/v1/simulation/{circuit_id}/status` endpoint:
   - Returns `{circuit_id, has_result, circuit_version, sim_version, is_stale}`
7. Update `main.py` to register the WebSocket endpoint
8. Write `backend/tests/integration/test_simulation_run_api.py`:
   - POST /simulation/run with valid Bell state circuit returns `SimulationResult` with correct basis probabilities
   - POST /simulation/run with wrong circuit_version returns 409
   - GET /simulation/{id}/latest returns the last result
   - GET /simulation/{id}/latest returns is_stale=True after circuit mutation

**Relevant Context:**
- `backend/app/db/repositories.py` — `save_simulation_result()` and `get_latest_simulation()` already implemented
- `backend/app/db/models.py` — `SimulationResultModel` schema already defined
- `backend/app/api/routers/simulation.py` — extend this file; keep `POST /single-qubit` unchanged
- FastAPI WebSocket: `from fastapi import WebSocket`, async connection pattern

---

### Sub-Task 3-C: Step-by-Step Execution Engine

**Status:** `[ ] pending`

**Intent:**  
Implement gate-by-gate execution that captures the quantum state after each gate, enabling the step-through execution mode. Each step produces a full `SimulationResult` snapshot. The user can inspect the state at any point in the circuit execution history.

**Expected Outcomes:**
- `simulate_circuit_steps(circuit: Circuit) -> List[SimulationResult]` function exists
- Each step snapshot records `execution_step` (0-indexed gate position)
- `GET /api/v1/simulation/{circuit_id}/steps` returns all step snapshots for the latest execution
- `GET /api/v1/simulation/{circuit_id}/steps/{step_index}` returns state at a specific step
- Frontend can step through the circuit; each step updates the Bloch sphere and state inspector

**Todo List:**
1. In `engine.py`, add `simulate_circuit_steps(circuit: Circuit) -> List[SimulationResult]`:
   - For each prefix of the gate sequence (0 gates, 1 gate, ..., n gates)
   - Build a sub-circuit up to gate at index `i`
   - Run statevector simulation on the sub-circuit
   - Build `SimulationResult` with `execution_step=i`
   - Return list of all snapshots
   - Note: Measure gates in mid-circuit complicate step-through (plan: skip measurement collapse for step-through; full collapse only in `simulate_circuit()`)
2. In `executor.py`, add `run_steps(circuit_id, circuit_version, db)` → saves all step snapshots to DB
   - Add `step_index` column to `simulation_results` table (Alembic migration)
   - Or store steps as a JSON array in a new `execution_runs` table
3. Add REST endpoints in `simulation.py`:
   - `POST /api/v1/simulation/run-steps` → triggers step-by-step execution
   - `GET /api/v1/simulation/{circuit_id}/steps` → list all step results
   - `GET /api/v1/simulation/{circuit_id}/steps/{step}` → specific step
4. Write tests for step execution: 3-gate circuit has 4 snapshots (before gate 0, after gate 0, after gate 1, after gate 2)

**Relevant Context:**
- `engine.py` — extend; `simulate_circuit()` from Sub-Task 3-A is the base
- DB schema change: add `step_index: Optional[int]` to `SimulationResultModel`

---

### Sub-Task 3-D: Database Schema Extension

**Status:** `[ ] pending`

**Intent:**  
Extend the SQLite schema to support Phase 3 simulation data: step-indexed results, execution run tracking, and measurement counts. Create Alembic migration.

**Expected Outcomes:**
- `simulation_results` table extended with `step_index` and `execution_id` columns
- New `execution_runs` table tracks each full simulation run (run_id, circuit_id, circuit_version, status, num_steps, started_at, completed_at)
- Alembic migration `0002_phase3_simulation_tables.py` created and runs cleanly
- All existing Phase 1/2 tests continue to pass

**Todo List:**
1. Add to `backend/app/db/models.py`:
   - `ExecutionRunModel` table: `run_id (PK)`, `circuit_id (FK)`, `circuit_version`, `status (enum: idle/running/completed/failed)`, `num_steps`, `started_at`, `completed_at`
   - Extend `SimulationResultModel`: add `step_index (Optional[int])`, `execution_run_id (Optional[FK])`
2. Add repository functions in `repositories.py`:
   - `create_execution_run(db, circuit_id, circuit_version) -> ExecutionRunModel`
   - `update_execution_run_status(db, run_id, status, num_steps?, completed_at?) -> ExecutionRunModel`
   - `get_execution_run(db, run_id) -> Optional[ExecutionRunModel]`
   - `list_execution_runs(db, circuit_id) -> List[ExecutionRunModel]`
   - `save_step_result(db, run_id, circuit_id, circuit_version, step_index, result_json) -> SimulationResultModel`
   - `get_step_result(db, run_id, step_index) -> Optional[SimulationResultModel]`
3. Create `backend/app/db/migrations/versions/0002_phase3_simulation_tables.py` Alembic migration
4. Update `create_tables()` in `database.py` to also create new tables (idempotent)

**Relevant Context:**
- `backend/app/db/models.py` — `SimulationResultModel` defined; extend it
- `backend/app/db/repositories.py` — existing save/get functions
- `backend/alembic.ini` — `script_location = app/db/migrations`
- No migration files exist yet; this is the first proper Alembic migration

---

### Sub-Task 3-E: Frontend Simulation Store & WebSocket Client

**Status:** `[ ] pending`

**Intent:**  
Extend the frontend state management to hold the full multi-qubit simulation result, the execution step, and the WebSocket connection. The existing `simulationStore.ts` handles single-qubit state; a new `multiSimStore.ts` manages the full `SimulationResult` and auto-simulation logic without replacing the Phase 1 store.

**Expected Outcomes:**
- New Zustand store `frontend/src/store/multiSimStore.ts` manages `SimulationResult | null`, execution status, current step, and auto-simulation
- New `frontend/src/hooks/useSimulationWebSocket.ts` manages WebSocket connection lifecycle
- New `frontend/src/api/simulationApi.ts` extended with `runSimulation()`, `getLatestSimulation()`, `runSteps()`, `getStep()`
- Auto-simulation: when `circuitStore.circuit` changes and `num_qubits <= 5` and circuit is valid → debounce 500ms → call `runSimulation()`
- When `num_qubits > 5`: circuit change sets `isStale = true`; Run button required
- WebSocket `simulation_complete` event updates `multiSimStore` with new result

**Todo List:**
1. Create `frontend/src/store/multiSimStore.ts`:
   ```typescript
   interface MultiSimState {
     result: SimulationResult | null
     isSimulating: boolean
     isStale: boolean
     currentStep: number | null
     executionRunId: string | null
     error: string | null
     
     setResult(result: SimulationResult): void
     setStale(isStale: boolean): void
     setSimulating(v: boolean): void
     setCurrentStep(step: number | null): void
     setError(msg: string): void
     clearResult(): void
   }
   ```
2. Create `frontend/src/hooks/useSimulationWebSocket.ts`:
   - Connect to `WS /ws/simulation/{circuitId}`
   - On `simulation_complete` event: call `multiSimStore.setResult(payload.result)`
   - On `simulation_error` event: call `multiSimStore.setError(payload.message)`
   - Reconnect on disconnect (exponential backoff, max 5 retries)
   - Disconnect on circuit change or component unmount
3. Extend `frontend/src/api/simulationApi.ts`:
   - `runSimulation(circuitId: string, circuitVersion: number): Promise<SimulationResult>`
   - `getLatestSimulation(circuitId: string): Promise<SimulationResult>`
   - `getSimulationStatus(circuitId: string): Promise<SimulationStatus>`
   - `runSteps(circuitId: string, circuitVersion: number): Promise<void>`
   - `getStep(circuitId: string, step: number): Promise<SimulationResult>`
4. Add `frontend/src/types/simulation.ts` extensions:
   - `ExecutionStatus` type: `'idle' | 'running' | 'completed' | 'failed'`
   - `SimulationStatus` interface
   - `WebSocketEvent` discriminated union
5. Add auto-simulation logic to `frontend/src/hooks/useAutoSimulation.ts`:
   - Subscribe to `circuitStore.circuit` changes
   - If `circuit.num_qubits <= AUTO_SIMULATE_THRESHOLD` and validation is clean: debounce 500ms then call `runSimulation()`
   - If `circuit.num_qubits > threshold`: set `isStale = true`
   - Cancel pending debounce when circuit changes again before it fires
   - Skip if circuit is invalid (use `circuitStore.validationIssues`)
6. Write Vitest tests for `useAutoSimulation.ts` logic (mock API calls)

**Relevant Context:**
- `frontend/src/store/simulationStore.ts` — Phase 1 single-qubit store; do NOT replace; keep both
- `frontend/src/store/circuitStore.ts` — subscribe to `circuit` changes
- `frontend/src/types/simulation.ts` — `SimulationResult`, `BasisStateAmplitude`, `ReducedQubitState` already defined

---

### Sub-Task 3-F: Per-Qubit Bloch Sphere — Multi-Qubit Integration

**Status:** `[ ] pending`

**Intent:**  
Connect the existing Three.js Bloch sphere to the multi-qubit simulation results. When a simulation completes, the Bloch sphere must display the reduced state of the selected qubit, not a manually-applied single gate. Add a qubit selector so the user can inspect any qubit's Bloch sphere.

**Expected Outcomes:**
- When a simulation result is available, the Bloch sphere displays the reduced state of `selectedQubitId`
- Mixed-state Bloch vectors (entangled qubits) display with arrow length proportional to purity
- Qubit selector tabs appear above the Bloch sphere when `num_qubits > 1`
- Phase 1 manual gate controls remain available as a secondary "single-qubit playground" mode
- Both modes are clearly labelled in the UI

**Todo List:**
1. Create `frontend/src/components/bloch/QubitSelector.tsx`:
   - Renders one tab per qubit (q0, q1, ... qn-1)
   - Clicking a tab calls `uiStore.selectQubit(qubitId)`
   - Selected tab highlighted
   - Only shown when `circuit.num_qubits > 1`
2. Modify `frontend/src/components/bloch/BlochSpherePanel.tsx`:
   - Add two modes: "Circuit Mode" (uses `multiSimStore.result`) and "Playground Mode" (uses `simulationStore`, Phase 1 controls)
   - In Circuit Mode: read `ReducedQubitState` from `multiSimStore.result.per_qubit` for the selected qubit
   - Pass `blochVector`, `magnitude=purity`, and `gateType=''` (no rotation axis in Circuit Mode) to `BlochSphereRenderer`
   - Show `QubitSelector` tabs above the sphere in Circuit Mode
   - If no simulation result yet: show placeholder / "Run simulation to see Bloch state"
   - Playground Mode: exactly Phase 1 behaviour, unchanged
3. The `BlochSphereRenderer.tsx` requires no changes — it already accepts `magnitude` for mixed states

**Relevant Context:**
- `frontend/src/components/bloch/BlochSpherePanel.tsx` — refactor; do not change `BlochSphereRenderer`
- `frontend/src/store/multiSimStore.ts` — created in Sub-Task 3-E
- `frontend/src/store/uiStore.ts` — `selectedQubitId` already tracked
- `backend/app/core/simulation/results.py` — `ReducedQubitState` has all needed fields

---

### Sub-Task 3-G: Quantum State Inspector Panel

**Status:** `[ ] pending`

**Intent:**  
Build the Quantum State Inspector — a panel that shows the full multi-qubit quantum state: statevector amplitudes, basis-state probabilities, selected-qubit density matrix information, measurement probabilities, and execution step information.

**Expected Outcomes:**
- `QuantumStateInspector` component renders in the right panel (below or replacing GatePropertiesPanel when a simulation result exists)
- `StateVectorTable` shows all 2^n basis states with complex amplitude (re + i·im) and probability
- `MeasurementProbabilityBar` shows probability bars for each basis state
- `SelectedQubitInfo` shows selected qubit's Bloch coordinates, purity, state label
- `EntanglementBadge` shows entanglement indicator if `entanglement_info.is_entangled = true`
- All values are formatted with consistent precision (4 decimal places for amplitudes; 1 decimal place for angles)

**Todo List:**
1. Create `frontend/src/components/inspector/QuantumStateInspector.tsx`:
   - Main container; reads from `multiSimStore.result`
   - Sections: Global State, Selected Qubit, Measurements, Execution Step
   - If no result: shows "Run simulation to inspect state"
2. Create `frontend/src/components/inspector/StateVectorTable.tsx`:
   - Renders basis states in order
   - Columns: Basis | Re(amplitude) | Im(amplitude) | Probability | Bar
   - Basis labels in big-endian qubit order (q0 leftmost)
   - Rows sorted by probability descending by default
   - Highlight rows with probability > 0.001
3. Create `frontend/src/components/inspector/MeasurementProbabilityBar.tsx`:
   - Horizontal bar chart of basis state probabilities
   - Each bar labelled with basis state and probability
   - Colour-coded (gradient from low to high probability)
4. Create `frontend/src/components/inspector/SelectedQubitInfo.tsx`:
   - Reads selected qubit's `ReducedQubitState` from `multiSimStore.result.per_qubit`
   - Shows: qubit label, Bloch coordinates (x, y, z), θ (polar), φ (azimuthal), purity, state label, mixed/pure badge
5. Create `frontend/src/components/inspector/EntanglementBadge.tsx`:
   - Shows "Entangled" badge if `is_entangled = true`
   - Shows which pairs are entangled
   - Disclaimer: "Purity-based indicator; detects bipartite entanglement only"
6. Mount `QuantumStateInspector` in the bottom panel (expand the BottomPanel) or in a new tab in the right panel
7. Add TypeScript types as needed in `frontend/src/types/simulation.ts`

**Relevant Context:**
- `frontend/src/components/layout/BottomPanel.tsx` — currently shows ValidationPanel; extend to include inspector tabs
- `frontend/src/store/multiSimStore.ts` — source of truth for state
- `backend/app/core/simulation/results.py` — `SimulationResult`, `BasisStateAmplitude`, `ReducedQubitState`, `EntanglementInfo`

---

### Sub-Task 3-H: Execution Controls & Simulation Status UI

**Status:** `[ ] pending`

**Intent:**  
Build the execution control UI: the Run button (TopNav), simulation status indicator, step-through controls, and stale simulation badge. Connect all controls to the simulation stores and API.

**Expected Outcomes:**
- TopNav Run button triggers `runSimulation()` and shows loading spinner
- Stale badge appears in TopNav when circuit changes after last simulation
- Step controls (Prev / Next / Reset) appear below the circuit editor when step-through mode is active
- Simulation status indicator shows: Idle / Running / Completed / Failed
- Run button is always available regardless of qubit count; auto-simulation handles ≤5 qubits automatically

**Todo List:**
1. Update `frontend/src/components/layout/TopNav.tsx`:
   - Connect Run button to `multiSimStore.isSimulating` and `runSimulation()`
   - Add stale indicator: amber dot when `multiSimStore.isStale = true`
   - Add `SimulationStatusBadge` inline in the nav
2. Create `frontend/src/components/simulation/SimulationStatusBadge.tsx`:
   - Shows "Idle" / "Running..." / "Complete" / "Failed" with coloured dot
   - Reading from `multiSimStore`
3. Create `frontend/src/components/simulation/ExecutionStepControls.tsx`:
   - Previous step / Next step / Reset to initial buttons
   - Current step indicator: "Step N / Total"
   - Only visible when `multiSimStore.currentStep !== null`
   - Mounted below the circuit editor canvas
4. Mount `useAutoSimulation` hook in `WorkspaceLayout.tsx` so it runs for the lifecycle of the workspace
5. Mount `useSimulationWebSocket` hook in `WorkspaceLayout.tsx`

**Relevant Context:**
- `frontend/src/components/layout/TopNav.tsx` — Run button already exists but is wired to `onRun` prop (undefined); wire to store
- `frontend/src/store/multiSimStore.ts` — `isSimulating`, `isStale`, `currentStep`
- `frontend/src/hooks/useAutoSimulation.ts` — from Sub-Task 3-E

---

### Sub-Task 3-I: Measurement Architecture

**Status:** `[ ] pending`

**Intent:**  
Implement the measurement model: probability calculation (from statevector), single-shot measurement simulation (state collapse), and multi-shot sampling. Distinguish clearly between "compute probability" and "perform measurement".

**Expected Outcomes:**
- `simulate_circuit()` from Sub-Task 3-A already computes all basis-state probabilities from the statevector (no collapse, deterministic)
- New `measure_circuit(circuit: Circuit, shots: int) -> MeasurementResult` function performs actual sampling
- `MeasurementResult` contains counts per basis state and the collapsed post-measurement state
- `POST /api/v1/simulation/measure` endpoint accepts `{circuit_id, circuit_version, shots}` and returns `MeasurementResult`
- Measurement gates in the circuit mark which qubits are measured; unmeasured qubits retain their quantum state

**Todo List:**
1. Add to `results.py`:
   - `MeasurementResult(BaseModel)` with fields: `simulation_id`, `circuit_id`, `circuit_version`, `shots`, `counts: Dict[str, int]` (basis string → count), `probabilities: Dict[str, float]`, `measured_qubit_ids: List[str]`, `measured_at: datetime`
2. In `engine.py`, add `measure_circuit(circuit: Circuit, shots: int = 1024) -> MeasurementResult`:
   - Use Qiskit Aer `AerSimulator` with `shots` parameter
   - Transpile and run circuit
   - Extract counts from result
   - Convert to `MeasurementResult`
3. Add `POST /api/v1/simulation/measure` endpoint in `simulation.py`:
   - Request: `{circuit_id: str, circuit_version: int, shots: int = 1024}`
   - Response: `MeasurementResult`
4. Add `measureCircuit()` to `frontend/src/api/simulationApi.ts`
5. Add measurement result display to `MeasurementProbabilityBar` component from Sub-Task 3-G
6. Write tests: Bell state measurement over 1000 shots — P(00) ≈ 0.5, P(11) ≈ 0.5 within statistical tolerance (±0.05)

**Relevant Context:**
- `backend/app/core/circuit/models.py` — `Measurement` model, `Gate.type == MEASURE`
- Qiskit measurement: circuits with Measure gates can be run on `AerSimulator` directly for counts

---

### Sub-Task 3-J: Comprehensive Testing & Performance Validation

**Status:** `[ ] pending`

**Intent:**  
Establish a complete test suite for Phase 3 that covers all quantum correctness requirements, API contracts, and synchronization behaviour. Document resource limits and performance observations.

**Expected Outcomes:**
- All 10 required tests from the specification pass
- Total test count: 93 existing + ~50 new = ~143 tests
- All tests pass with 0 failures
- `npm run build` succeeds with 0 TypeScript errors
- Performance documentation created for 1-10 qubit circuits

**Todo List:**

*Backend unit tests — `backend/tests/unit/test_multi_qubit_engine.py` (from Sub-Task 3-A):*
- Test 1: Pauli-X from |0⟩ → |1⟩
- Test 2: Hadamard from |0⟩ → (|0⟩+|1⟩)/√2 with P(0)=P(1)=0.5
- Test 3: Bell state — statevector, probabilities, reduced Bloch vectors
- Test 4: RX/RY/RZ at known angles against analytical results
- Test 5: Measurement probability calculation vs. sampling
- Test 6: SWAP gate — qubit state exchange
- Test 7: Density matrix properties (trace, Hermiticity, positivity, normalisation)
- Test 8: Partial trace on product states and entangled states
- Test 9: Bloch sphere coordinates for all 6 named states
- Test 10: Circuit version conflict detection

*Backend integration tests — `backend/tests/integration/test_simulation_run_api.py`:*
- POST /simulation/run → Bell state → correct result
- POST /simulation/run → version conflict → 409
- GET /simulation/{id}/latest → stale detection
- POST /simulation/measure → Bell state counts → correct distribution
- POST /simulation/run-steps → 3-gate circuit → 4 snapshots

*Frontend unit tests — Vitest:*
- `useAutoSimulation`: triggers for ≤5 qubits, skips for >5, skips invalid circuits
- `multiSimStore`: state transitions (idle → simulating → complete)
- `StateVectorTable`: renders correct basis labels with probabilities
- WebSocket hook: handles reconnect, `simulation_complete` event

*Performance documentation — `PHASE_3_PERFORMANCE_NOTES.md`:*
- Memory: 2^n complex amplitudes × 16 bytes/complex = memory requirement table (1-20 qubits)
- Practical limit with Qiskit Aer on typical laptop: ~25-30 qubits (not relevant for initial product)
- Phase 3 target: ≤10 qubits supported, ≤1 second simulation on 2-core machine
- Auto-simulate threshold of 5 qubits is a product policy, not a technical limit

**Relevant Context:**
- `backend/tests/unit/` — existing test structure to extend
- `backend/tests/integration/` — integration test pattern to follow
- `frontend/src/utils/*.test.ts` — Vitest test pattern

---

### Sub-Task 3-K: PHASE_3_ARCHITECTURE.md Documentation

**Status:** `[ ] pending`

**Intent:**  
Produce the final Phase 3 architecture document that records what was built, the data contracts, the qubit ordering convention, API reference, and Phase 4 prerequisites.

**Expected Outcomes:**
- `PHASE_3_ARCHITECTURE.md` file created in repo root
- Documents all new backend modules, frontend components, API endpoints, DB changes
- Declares the canonical qubit ordering convention formally
- Lists all new tests and their pass status
- Lists Phase 4 prerequisites

**Todo List:**
1. Write `PHASE_3_ARCHITECTURE.md` with sections: Objectives, Implementation Summary, Qubit Ordering Convention, API Reference, DB Schema Changes, Frontend Components, Test Summary, Phase 4 Prerequisites
2. Update `ROADMAP.md` Phase 3 status to "Complete"
3. Update `main.py` health check: `{"status": "ok", "phase": 3}`

---

## Technical Decisions and Constraints

### Qiskit API (Qiskit 2.6.2 installed)

The venv has Qiskit 2.6.2 and Qiskit Aer 0.18.4. The plan uses:
- `Statevector(qc).data` to extract statevector array
- `AerSimulator().run(qc, shots=N)` for measurement sampling
- `qiskit.quantum_info.partial_trace()` or manual numpy implementation for reduced density matrices

`requirements.txt` will be updated to reflect actual installed versions.

### Qubit Ordering Convention

Qiskit uses **little-endian**: qubit 0 is the least significant bit in bitstring ordering. `|q(n-1)...q1 q0⟩`. For user-facing display the plan adopts big-endian: `|q0 q1...q(n-1)⟩`. This is documented explicitly and enforced at the boundary between Qiskit results and the API response.

### WebSocket Architecture

FastAPI WebSocket with per-circuit subscription. No Redis, no external broker. Module-level `ConnectionManager` singleton. Sufficient for Phase 3 (single-server, local development). Phase 6 can add Redis Pub/Sub if multi-instance is needed.

### No LLM Dependency

All simulation values come from Qiskit Aer. The `SimulationResult` schema is designed so it can be passed directly to the LangGraph agent context in Phase 4 without the LLM performing any calculations.

### Partial Trace Implementation

`qiskit.quantum_info.partial_trace(Statevector(sv), qargs)` exists in Qiskit 2.x and returns a `DensityMatrix`. This is the preferred approach over a manual numpy implementation as it handles qubit ordering correctly by convention.

### State-Vector Persistence

Full statevector snapshots are stored as JSON in `simulation_results.result_json`. For ≤10 qubits the maximum is 1024 complex amplitudes × 2 floats = 16 KB per snapshot — acceptable for SQLite. For step-through on a 10-qubit, 50-gate circuit this is ~800 KB total, also acceptable.

---

## Milestone Ordering

```
3-D (DB schema)   ←── required by 3-B and 3-C
3-A (Engine)      ←── required by 3-B, 3-C, 3-I
3-B (REST + WS)   ←── required by 3-E, 3-H
3-C (Steps)       ←── required by 3-E, 3-H
3-E (Frontend store + WS) ←── required by 3-F, 3-G, 3-H
3-F (Bloch multi) ←── parallel with 3-G, 3-H
3-G (Inspector)   ←── parallel with 3-F, 3-H
3-H (Exec controls) ←── parallel with 3-F, 3-G
3-I (Measurement) ←── can run after 3-B
3-J (Tests)       ←── after all above
3-K (Docs)        ←── last
```

**Recommended implementation order:** 3-D → 3-A → 3-B → 3-C → 3-E → 3-F → 3-G → 3-H → 3-I → 3-J → 3-K

---

## Definition of Done

Phase 3 is complete when ALL of the following are true:

**Quantum Correctness:**
- [ ] Bell state circuit produces statevector `[1/√2, 0, 0, 1/√2]` (or equivalent up to global phase)
- [ ] Bell state P(|00⟩) = 0.5, P(|11⟩) = 0.5, P(|01⟩) = 0, P(|10⟩) = 0
- [ ] Both Bell state qubits show Bloch vector ≈ (0, 0, 0) in the UI
- [ ] H gate on |0⟩ shows Bloch vector (1, 0, 0) in multi-qubit mode
- [ ] SWAP gate exchanges qubit states correctly

**UI Synchronization:**
- [ ] After running a circuit, Bloch sphere, state inspector, and measurement panel all update from the same `SimulationResult`
- [ ] Changing a gate marks the simulation as stale (amber indicator)
- [ ] Auto-simulation fires for ≤5-qubit valid circuits after 500ms debounce
- [ ] Run button works for all circuit sizes
- [ ] WebSocket delivers `simulation_complete` within 2 seconds for ≤5-qubit circuits

**Tests:**
- [ ] All 93 existing tests continue to pass
- [ ] At least 50 new tests added (Phase 3 engine, API, frontend)
- [ ] `npm run build` with 0 TypeScript errors

**Documentation:**
- [ ] `PHASE_3_ARCHITECTURE.md` created
- [ ] Qubit ordering convention formally documented
- [ ] `ROADMAP.md` Phase 3 marked complete

---

## Technical Risks and Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Qiskit 2.x API differences from planned usage | Medium | High | Verify `Statevector(qc).data`, `partial_trace()` signature before writing engine code |
| Qubit ordering inconsistency between Qiskit and display | High | High | Define canonical convention in Sub-Task 3-A; add regression tests for all qubit orderings |
| WebSocket connection drops in dev mode (HMR) | High | Low | Implement reconnect logic in `useSimulationWebSocket.ts` |
| Statevector JSON too large for SQLite for >10 qubits | Low | Medium | Phase 3 targets ≤10 qubits; document limit; truncate storage for >10 qubits |
| Auto-simulation fires for every keystroke | High | Medium | Debounce 500ms; cancel pending on new mutation; check validity before firing |
| Measurement sampling introduces non-determinism in tests | Medium | Medium | Test probability calculations (deterministic) separately from count statistics; use large shot counts with wide tolerances |
| Step-through execution slow for deep circuits | Medium | Low | Profile; cache sub-circuit results; consider lazy evaluation |
| `requirements.txt` version mismatch confuses future contributors | Medium | Low | Update immediately in Sub-Task 3-A |

---

## New Files Created in Phase 3

**Backend:**
- `backend/app/core/simulation/executor.py` — `SimulationExecutor` service
- `backend/app/api/ws.py` — WebSocket `ConnectionManager`
- `backend/app/db/migrations/versions/0002_phase3_simulation_tables.py` — Alembic migration
- `backend/tests/unit/test_multi_qubit_engine.py` — quantum correctness tests
- `backend/tests/integration/test_simulation_run_api.py` — API integration tests

**Backend (extended, not replaced):**
- `backend/app/core/simulation/engine.py` — add `_circuit_to_qiskit()`, `simulate_circuit()`, `simulate_circuit_steps()`, `measure_circuit()`
- `backend/app/core/simulation/bloch.py` — add `partial_trace_qubit()`
- `backend/app/core/simulation/results.py` — add `MeasurementResult`
- `backend/app/api/routers/simulation.py` — add new endpoints
- `backend/app/db/models.py` — add `ExecutionRunModel`, extend `SimulationResultModel`
- `backend/app/db/repositories.py` — add execution run CRUD
- `backend/app/main.py` — register WebSocket endpoint

**Frontend:**
- `frontend/src/store/multiSimStore.ts`
- `frontend/src/hooks/useSimulationWebSocket.ts`
- `frontend/src/hooks/useAutoSimulation.ts`
- `frontend/src/components/bloch/QubitSelector.tsx`
- `frontend/src/components/inspector/QuantumStateInspector.tsx`
- `frontend/src/components/inspector/StateVectorTable.tsx`
- `frontend/src/components/inspector/MeasurementProbabilityBar.tsx`
- `frontend/src/components/inspector/SelectedQubitInfo.tsx`
- `frontend/src/components/inspector/EntanglementBadge.tsx`
- `frontend/src/components/simulation/SimulationStatusBadge.tsx`
- `frontend/src/components/simulation/ExecutionStepControls.tsx`

**Documentation:**
- `PHASE_3_ARCHITECTURE.md`
- `PHASE_3_PERFORMANCE_NOTES.md`
