# Phase 3 Architecture — Quantum Simulation Engine, State Management & Visualization Synchronization

**Status:** Complete  
**Tests:** 147 passing (93 Phase 1/2 + 54 new Phase 3)  
**TypeScript errors:** 0  
**Build:** Passing  

---

## Overview

Phase 3 wires together the quantum simulation engine (Qiskit/Qiskit Aer) with the
circuit editor and all visualization components. It establishes the canonical
multi-qubit simulation pipeline: circuit definition → Qiskit translation → statevector
simulation → per-qubit partial trace → Bloch sphere display + state inspector.

---

## 1. Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend                              │
│                                                              │
│  CircuitEditor ──► useAutoSimulation ──► multiSimStore       │
│       │            (debounced, ≤5q)       │                  │
│       │                                   ▼                  │
│       │                            simulationApi.ts          │
│       │                                   │                  │
│       └────────────────────────────────── ┤                  │
│                                           │                  │
│  BlochSpherePanel ◄─── multiSimStore      │                  │
│    └─ QubitSelector                       │                  │
│    └─ SelectedQubitInfo                   │                  │
│                                           │                  │
│  BottomPanel                              │                  │
│    ├─ Validation                          │                  │
│    ├─ QuantumStateInspector ◄── store     │                  │
│    │    ├─ MeasurementProbabilityBar      │                  │
│    │    ├─ StateVectorTable               │                  │
│    │    ├─ Qubits tab                     │                  │
│    │    └─ Measure tab                    │                  │
│    └─ AI Agent (Phase 4 placeholder)      │                  │
│                                           │                  │
│  TopNav: Run ──────────────────────────── ┤                  │
│          SimulationStatusBadge            │                  │
│                                           │                  │
│  ExecutionStepControls ◄─── store         │                  │
│       ▲                                   │                  │
│  useSimulationWebSocket (WS events)       │                  │
└───────────────────────────┬───────────────┘
                            │  REST + WebSocket
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                        Backend (FastAPI)                      │
│                                                              │
│  POST /api/v1/simulation/run          → SimulationExecutor   │
│  GET  /api/v1/simulation/{id}/latest  → DB lookup            │
│  GET  /api/v1/simulation/{id}/status  → ExecutionRun         │
│  POST /api/v1/simulation/steps        → step-by-step         │
│  GET  /api/v1/simulation/steps/{run}  → DB lookup            │
│  POST /api/v1/simulation/measure      → AerSimulator         │
│  WS   /api/v1/simulation/ws/{id}      → ConnectionManager    │
│                                                              │
│  SimulationEngine                                            │
│    ├─ _circuit_to_qiskit()   Circuit → QuantumCircuit        │
│    ├─ simulate_circuit()     → SimulationResult              │
│    ├─ simulate_circuit_steps()→ List[SimulationResult]       │
│    └─ measure_circuit()      → MeasurementResult             │
│                                                              │
│  BlochModule                                                 │
│    ├─ partial_trace_qubit()  sv → 2×2 density matrix         │
│    └─ qubit_bloch_from_statevector() → ReducedQubitState     │
│                                                              │
│  DB (SQLite)                                                 │
│    ├─ simulation_results (extended: step_index, run_id)      │
│    └─ execution_runs (new table)                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Quantum Correctness: Key Design Decisions

### 2.1 Statevector Simulation (not density matrix)

Qiskit's `Statevector.evolve()` is used for all simulation. This is exact for
circuits without noise. Noisy simulation is out of scope for Phase 3.

### 2.2 Partial Trace for Per-Qubit Bloch Vectors

In entangled systems, individual qubits have **mixed** reduced states. The Bloch
vector cannot be derived from the global statevector directly — it must be computed
via partial trace:

```
ρ_k = Tr_{all qubits except k}(|ψ⟩⟨ψ|)
```

The `partial_trace_qubit()` function implements this directly on the statevector array,
using Qiskit's little-endian bit ordering (qubit k is bit k of the index).

This is the **only mathematically correct** way to display Bloch vectors for qubits
in entangled states. The Phase 1 Bloch sphere playground used `bloch_from_statevector`
which is only valid for single-qubit pure states.

### 2.3 Qubit Ordering Convention

| Layer         | Convention                        | Example (2 qubits)      |
|---------------|-----------------------------------|-------------------------|
| Qiskit internal | little-endian (q0 = LSB)        | index 1 → `q0=1, q1=0` |
| API / UI display | big-endian (q0 leftmost)       | `\|10⟩` for index 1    |

The conversion happens in `_statevector_to_basis_amplitudes()` using:
```python
be_label = "".join(str((i >> k) & 1) for k in range(num_qubits))
```

### 2.4 Entanglement Detection

Purity-based detection: `Tr(ρ_k²) < 0.9999` indicates qubit k is entangled with the rest.
This correctly identifies bipartite entanglement but does not distinguish types
(e.g., genuine multipartite entanglement vs pairwise entanglement in GHZ states).
The UI displays an explicit disclaimer about this limitation.

### 2.5 Measurement Convention

`simulate_circuit()` treats Measure gates as ignorable for statevector simulation —
the statevector represents the state before measurement collapse.

`measure_circuit()` calls AerSimulator with shots-based sampling. Count keys from
Qiskit's little-endian format are reversed to big-endian for API/UI consistency.

---

## 3. Data Flow: Circuit Change → Simulation → UI Update

```
1. User adds/removes gate in CircuitEditor
2. Gate mutation goes to backend → circuit.version increments
3. circuitStore.circuit updated with new version
4. useAutoSimulation detects version change (≤5 qubits, no errors)
5. Debounce fires after 500ms
6. multiSimStore.runSimulation(circuitId, version) called
7. POST /api/v1/simulation/run → SimulationEngine
8. SimulationResult returned and stored in multiSimStore.currentResult
9. BlochSpherePanel reads per_qubit[selectedQubitIndex] → renders Bloch sphere
10. QuantumStateInspector reads statevector → renders probability bars
11. EntanglementBadge reads entanglement_info → displays entanglement status
```

For circuits >5 qubits: steps 4-5 skipped; user presses Run button manually.

---

## 4. New Files Created in Phase 3

### Backend

| File | Purpose |
|------|---------|
| `app/db/models.py` | Added `ExecutionRunModel`, extended `SimulationResultModel` |
| `app/db/repositories.py` | Added execution run + step result functions |
| `app/db/migrations/versions/0002_phase3_simulation.py` | Alembic migration |
| `app/core/simulation/engine.py` | Added `simulate_circuit`, `simulate_circuit_steps`, `measure_circuit`, `_circuit_to_qiskit` |
| `app/core/simulation/bloch.py` | Added `partial_trace_qubit`, `qubit_bloch_from_statevector` |
| `app/core/simulation/results.py` | Added `MultiQubitSimRequest`, `MultiQubitSimResponse`, `MeasurementResult` |
| `app/api/ws.py` | `ConnectionManager` singleton for WebSocket broadcasting |
| `app/api/routers/simulation.py` | All Phase 3 endpoints + WebSocket route |

### Frontend

| File | Purpose |
|------|---------|
| `src/types/simulation.ts` | Extended with Phase 3 types |
| `src/api/simulationApi.ts` | Extended with all Phase 3 API functions |
| `src/store/multiSimStore.ts` | Canonical multi-qubit simulation Zustand store |
| `src/hooks/useSimulationWebSocket.ts` | WebSocket hook with auto-reconnect |
| `src/hooks/useAutoSimulation.ts` | Debounced auto-simulation hook |
| `src/components/bloch/QubitSelector.tsx` | Per-qubit selection with purity indicator |
| `src/components/inspector/EntanglementBadge.tsx` | Entanglement status indicator |
| `src/components/inspector/MeasurementProbabilityBar.tsx` | Visual probability bars |
| `src/components/inspector/StateVectorTable.tsx` | Amplitude table with complex notation |
| `src/components/inspector/SelectedQubitInfo.tsx` | Per-qubit telemetry |
| `src/components/inspector/QuantumStateInspector.tsx` | Tabbed state inspector |
| `src/components/simulation/SimulationStatusBadge.tsx` | Execution status badge |
| `src/components/simulation/ExecutionStepControls.tsx` | Step navigation controls |

### Modified

| File | Changes |
|------|---------|
| `src/components/bloch/BlochSpherePanel.tsx` | Circuit mode + playground mode toggle |
| `src/components/layout/TopNav.tsx` | Wired Run button, SimulationStatusBadge |
| `src/components/layout/BottomPanel.tsx` | Tabbed panel (Validation/Inspector/Agent) |
| `src/components/layout/WorkspaceLayout.tsx` | Mounts auto-sim + WS hooks |
| `tailwind.config.js` | Added `ql-purple` color |
| `src/index.css` | Added `.step-btn` component class |
| `requirements.txt` | Updated to qiskit==2.6.2, qiskit-aer==0.18.4, websockets==13.1 |

---

## 5. Test Coverage

| Test file | Count | Coverage |
|-----------|-------|----------|
| `tests/unit/test_multi_qubit_engine.py` | 31 | Engine functions, Bell/GHZ/SWAP, partial trace, entanglement |
| `tests/integration/test_simulation_run_api.py` | 23 | All Phase 3 endpoints |
| Existing Phase 1/2 tests | 93 | Unchanged, still passing |
| **Total** | **147** | |

---

## 6. Known Limitations

1. **WebSocket broadcasting not async**: The `POST /simulation/run` endpoint is synchronous.
   WebSocket events (simulation_started, simulation_completed) are not broadcast during the
   REST call. Broadcasting will be added in Phase 5 when the agent triggers simulations.
   For Phase 3, the WebSocket delivers the initial state on connect and can receive
   push events when explicitly triggered.

2. **Large circuits >5 qubits**: The 2^n statevector grows exponentially. Auto-simulation
   is disabled for >5 qubits. Users must press Run manually. No explicit limit is enforced
   above 5 qubits for the manual path — a 20-qubit circuit would require ~8MB of memory
   but complete successfully. Consider adding a hard limit in Phase 5.

3. **measure_circuit initialize overhead**: For measurement with custom initial states,
   the circuit uses Qiskit's `initialize` instruction which adds decomposition overhead.
   For all-|0⟩ initial states this could be optimized to skip initialization.

4. **Partial trace complexity**: The current implementation is O(4^n) in time and space.
   For n≤10 qubits this is negligible. For larger circuits, numpy tensor operations
   should replace the nested loop in `partial_trace_qubit()`.

---

## 7. Phase 4 Prerequisites (AI Agent)

Phase 3 establishes everything the Phase 4 agent will need:

- `multiSimStore.currentResult` → agent can inspect the quantum state
- `multiSimStore.runSimulation()` → agent can trigger re-simulation
- `circuitStore.circuit` → agent can read the current circuit
- All REST endpoints → agent tools can call them
- WebSocket hub → agent-triggered simulations can push results to UI
- `circuit.version` on every mutation → agent can check for version conflicts

---

*Document generated at end of Phase 3 implementation.*
