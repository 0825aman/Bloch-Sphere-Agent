# QubitLab — Phase 2 Architecture

## Multi-Qubit Quantum Circuit Editor

> **Status:** Complete  
> **Date:** 2026-12-01  
> **Tests:** 93 backend + 13 frontend = 106 total (all passing)  
> **Build:** `npm run build` succeeds with zero TypeScript errors

---

## 1. What Phase 2 Delivers

Phase 2 builds the complete multi-qubit circuit editing layer on top of the Phase 1 Bloch sphere simulator. After this phase the user can:

- Create circuits with up to 10 qubits
- Browse a categorized gate library (20 gate types)
- Drag gates from the library onto the circuit canvas
- Place, move, replace, and delete gates
- Add controlled gates (CNOT, CZ, CCX) with automatic control-target wiring
- Set rotation parameters (θ) for Rx, Ry, Rz gates with presets
- Undo any modification
- See real-time structural validation (errors and warnings)
- Identify and click on validation issues to highlight affected gates
- Persist the circuit across browser reloads (SQLite)

The Phase 1 Bloch sphere remains intact in the right panel.

---

## 2. Architecture

### 2.1 System Layers

```
┌──────────────────────────────────────────────────────────────────┐
│  Frontend (React + TypeScript + Vite)                            │
│                                                                  │
│  WorkspaceLayout                                                 │
│  ├── TopNav         (undo, run, panel toggles)                   │
│  ├── LeftPanel      (GateLibrary + QubitManager)                 │
│  ├── CentralPanel   (CircuitEditor — React Flow)                 │
│  │   ├── QubitLane  (wire rows)                                  │
│  │   ├── GateNode   (gate symbols)                               │
│  │   ├── ControlEdge (vertical control lines)                    │
│  │   └── MeasurementNode (meter symbol)                          │
│  ├── RightPanel     (GatePropertiesPanel + BlochSpherePanel)     │
│  └── BottomPanel    (ValidationPanel)                            │
│                                                                  │
│  Zustand Stores:                                                 │
│  ├── circuitStore   (circuit data, all mutations)                │
│  ├── uiStore        (selection, panel state, drag)               │
│  └── simulationStore (Phase 1 Bloch sphere — unchanged)          │
│                                                                  │
│  API Clients:                                                    │
│  ├── circuitApi.ts  (Phase 2 mutations)                          │
│  └── simulationApi.ts (Phase 1 — unchanged)                      │
├──────────────────────────────────────────────────────────────────┤
│  Backend (FastAPI + Pydantic + SQLAlchemy + SQLite)              │
│                                                                  │
│  Routers:                                                        │
│  ├── /api/v1/circuit/{id}/gates    (CRUD)                        │
│  ├── /api/v1/circuit/{id}/qubits   (CRUD)                        │
│  ├── /api/v1/circuit/{id}/undo     (undo)                        │
│  ├── /api/v1/circuit/{id}/validate (validation)                  │
│  └── /api/v1/circuit/{id}          (rename + history)            │
│                                                                  │
│  Services:                                                       │
│  ├── CircuitMutationService  (all state changes)                 │
│  └── CircuitValidator        (structural rules)                  │
│                                                                  │
│  Database: SQLite (circuits + circuit_history)                   │
└──────────────────────────────────────────────────────────────────┘
```

### 2.2 Mutation Flow

Every circuit change follows this exact path:

```
User action (drag / button / keyboard)
        │
        ▼
circuitStore action (addGate / removeGate / etc.)
        │
        ▼
circuitApi.ts → POST/DELETE/PATCH /api/v1/circuit/{id}/...
        │
        ▼
FastAPI router → CircuitMutationService.{method}()
        │
        ▼
CircuitValidator.validate_add_gate() / validate_remove_gate() / etc.
  → ERROR → HTTP 422 (mutation rejected, circuit unchanged)
  → OK    → apply mutation + save_mutation() + update_circuit()
        │
        ▼
Backend returns updated Circuit JSON (HTTP 200/201)
        │
        ▼
circuitStore.setCircuit(updated)
        │
        ▼
circuitStore.validateCircuit() → GET /validate → store validationIssues
        │
        ▼
React Flow re-renders from updated circuit.gates
```

### 2.3 Version Conflict Detection

Every mutation request carries `circuit_version`. If the stored version differs, the backend returns HTTP 409:

```json
{
  "error": "VERSION_CONFLICT",
  "message": "Circuit version mismatch: client has 3, server has 4.",
  "server_version": 4
}
```

The frontend store will re-fetch the circuit and retry if needed (Phase 4+ agent integration).

---

## 3. File Inventory

### 3.1 Backend — New Files

| File | Lines | Responsibility |
|------|-------|---------------|
| `app/core/circuit/mutations.py` | 282 | CircuitMutationService — all validated circuit mutations |
| `app/core/circuit/validator.py` | 175 | CircuitValidator — structural validation engine |
| `tests/unit/test_circuit_mutations.py` | 198 | 19 unit tests for mutations service |
| `tests/unit/test_circuit_validator.py` | 162 | 19 unit tests for validator |
| `tests/integration/test_circuit_mutations_api.py` | 218 | 17 integration tests for all new endpoints |

### 3.2 Backend — Modified Files

| File | Change |
|------|--------|
| `app/core/circuit/models.py` | Added `I`, `BARRIER` to GateType; added `ValidationSeverity`, `ValidationIssue`, `ValidationResult` |
| `app/api/routers/circuit.py` | Added 11 new endpoints (complete rewrite) |
| `app/db/repositories.py` | Added `delete_circuit()`, `save_simulation_result()`, `get_latest_simulation()`; added `flag_modified()` |
| `app/main.py` | Phase indicator updated to 2 |

### 3.3 Frontend — New Files

| File | Responsibility |
|------|---------------|
| `src/store/circuitStore.ts` | Canonical circuit state; all mutation actions |
| `src/store/uiStore.ts` | Selection, panel visibility, drag state |
| `src/api/circuitApi.ts` | All circuit API calls |
| `src/components/layout/WorkspaceLayout.tsx` | 4-panel layout |
| `src/components/layout/TopNav.tsx` | Project name, undo, run buttons |
| `src/components/layout/LeftPanel.tsx` | GateLibrary + QubitManager container |
| `src/components/layout/RightPanel.tsx` | Bloch sphere + properties container |
| `src/components/layout/BottomPanel.tsx` | Validation panel (expandable) |
| `src/components/circuit/CircuitEditor.tsx` | React Flow quantum circuit canvas |
| `src/components/circuit/GateNode.tsx` | React Flow custom node — gate symbol |
| `src/components/circuit/QubitLane.tsx` | React Flow custom node — qubit wire |
| `src/components/circuit/ControlEdge.tsx` | React Flow custom edge — control line |
| `src/components/circuit/MeasurementNode.tsx` | React Flow custom node — measurement symbol |
| `src/components/circuit/GateLibrary.tsx` | Categorized draggable gate palette |
| `src/components/circuit/QubitManager.tsx` | Add/remove qubits |
| `src/components/circuit/GatePropertiesPanel.tsx` | Selected gate details + rotation editor |
| `src/components/circuit/ValidationPanel.tsx` | Validation error/warning list |
| `src/components/circuit/EmptyCircuitPrompt.tsx` | New circuit creation screen |
| `src/components/circuit/gateColors.ts` | Gate type → Tailwind color mapping |

### 3.4 Frontend — Modified Files

| File | Change |
|------|--------|
| `src/App.tsx` | Now renders `<WorkspaceLayout />` instead of `<BlochSpherePanel />` |
| `src/types/circuit.ts` | Added `'I'`, `'Barrier'`; added `ValidationIssue`, `ValidationResult`, `ValidationSeverity` |
| `src/index.css` | Added `.nav-btn`, `.gate-pill`, `.gate-node` and related component classes |
| `src/store/simulationStore.ts` | Minor: removed unused `GateType` import |
| `src/components/bloch/BlochSphereRenderer.tsx` | Minor: removed unused `useCallback`, `stateLabel` destructure |

### 3.5 Protected Files (unchanged)

`engine.py`, `bloch.py`, `results.py`, `BlochSphereRenderer.tsx` internals, `blochCoordinates.ts`, `stateLabels.ts`, `0001_initial_schema.py`

---

## 4. API Reference (Phase 2 Additions)

All endpoints under `/api/v1`.

### Gate Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/circuit/{id}/gates` | Add gate; returns updated circuit |
| DELETE | `/circuit/{id}/gates/{gate_id}` | Remove gate |
| PUT | `/circuit/{id}/gates/{gate_id}` | Replace gate type |
| PATCH | `/circuit/{id}/gates/{gate_id}/params` | Update rotation parameters |
| PATCH | `/circuit/{id}/gates/{gate_id}/position` | Move gate to new step/qubit |

### Qubit Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/circuit/{id}/qubits` | Add qubit |
| DELETE | `/circuit/{id}/qubits/{qubit_id}` | Remove qubit (fails if gates reference it) |

### Mutation Control

| Method | Path | Description |
|--------|------|-------------|
| POST | `/circuit/{id}/undo` | Revert to previous version |
| POST | `/circuit/{id}/validate` | Run full structural validation |
| PATCH | `/circuit/{id}` | Rename circuit |

### Error Codes

| Code | HTTP | Meaning |
|------|------|---------|
| `VERSION_CONFLICT` | 409 | Client circuit version is stale |
| `VALIDATION_FAILED` | 422 | Mutation rejected due to validation errors |
| `NOTHING_TO_UNDO` | 422 | No previous state to undo |
| `CIRCUIT_NOT_FOUND` | 404 | Circuit ID not found |

---

## 5. Validation Rules

### Error Codes (block mutation)

| Code | Trigger |
|------|---------|
| `INVALID_QUBIT_REFERENCE` | Gate references qubit not in circuit |
| `CONTROL_EQUALS_TARGET` | Control and target qubit are the same |
| `MISSING_CONTROL_QUBIT` | CNOT/CZ/CCX added without a control qubit |
| `MISSING_ROTATION_PARAMETER` | RX/RY/RZ has no theta or non-finite theta |
| `INVALID_STEP` | Step < 0 |
| `GATE_NOT_FOUND` | Gate ID not in circuit for removal |
| `QUBIT_NOT_FOUND` | Qubit ID not in circuit |
| `QUBIT_IN_USE` | Removing a qubit that has gates referencing it |

### Warning Codes (allow but flag)

| Code | Trigger |
|------|---------|
| `CANCELLING_GATES` | Two adjacent gates on same qubit likely cancel (X/X, S/S†, etc.) |

---

## 6. Test Summary

```
Backend: 93 tests (all passing)
  tests/unit/test_bloch_vectors.py         14 tests  (Phase 1)
  tests/unit/test_simulation_engine.py     15 tests  (Phase 1)
  tests/unit/test_circuit_validator.py     19 tests  (Phase 2 NEW)
  tests/unit/test_circuit_mutations.py     19 tests  (Phase 2 NEW)
  tests/integration/test_circuit_api.py     9 tests  (Phase 1)
  tests/integration/test_circuit_mutations_api.py  17 tests  (Phase 2 NEW)

Frontend: 13 tests (all passing)
  src/utils/blochCoordinates.test.ts       13 tests  (Phase 1)

Total: 106 tests passing
```

---

## 7. Running Phase 2

### Backend

```powershell
cd backend
$python = ".\.venv\Scripts\python.exe"
& $python run.py
# → http://localhost:8000
```

### Frontend

```powershell
cd frontend
npm run dev
# → http://localhost:5173
```

The Vite dev server proxies `/api` and `/ws` to `localhost:8000`.

---

## 8. Known Phase 2 Limitations

1. **Multi-qubit simulation** — CNOT, CZ, SWAP, CCX are editable in the circuit editor but simulation is deferred to Phase 3.
2. **Bloch sphere** — still shows single-qubit state from Phase 1 manual gate controls. Phase 3 will connect it to the multi-qubit simulation engine.
3. **WebSocket sync** — not yet implemented; all updates are HTTP request/response.
4. **No redo stack** — only undo is supported. Redo stack requires Phase 6 or SQLite-persisted redo state.
5. **Drag-to-canvas controlled gates** — when a user drags CNOT/CZ onto a single-qubit circuit, it is silently rejected. The user must have ≥2 qubits first.

---

## 9. Phase 3 Prerequisites

Before Phase 3 can begin:

- ✅ `CircuitMutationService` provides the validated circuit structure for Qiskit consumption
- ✅ `Circuit.gates` includes multi-qubit gate definitions with `controls` and `targets`
- ✅ Backend endpoint `GET /circuit/{id}` returns the full circuit JSON needed by the simulation engine
- ✅ `SimulationResultModel` and `save_simulation_result()` repository function exist for storing results
- 🔲 Phase 3 must add `simulate_multi_qubit()` to `engine.py` using Qiskit Aer statevector simulator
- 🔲 Phase 3 must add WebSocket hub for pushing simulation results to the frontend
- 🔲 Phase 3 must connect `circuitStore.validateCircuit()` auto-trigger to simulation auto-trigger
