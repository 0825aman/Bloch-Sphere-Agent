# QubitLab — Phase 2 Implementation Plan
## Multi-Qubit Quantum Circuit Editor

> **Status:** Planning — Awaiting approval  
> **Date:** 2026-12-01  
> **Prerequisite:** Phase 1 complete (51/51 tests passing)

---

## 1. What Phase 1 Actually Delivered

This section documents only what has been verified in the actual codebase — not what appears in architecture documents alone.

### ✅ Fully Implemented in Phase 1

| Component | File | Verified |
|-----------|------|---------|
| FastAPI app with CORS + lifespan | `backend/app/main.py` | ✅ |
| Config via pydantic-settings | `backend/app/config.py` | ✅ |
| SQLite + WAL mode + SQLAlchemy | `backend/app/db/database.py` | ✅ |
| ORM models: projects, circuits, circuit_history, simulation_results | `backend/app/db/models.py` | ✅ |
| Repository layer (migration seam) | `backend/app/db/repositories.py` | ✅ |
| Alembic migration revision 0001 | `backend/app/db/migrations/versions/0001_initial_schema.py` | ✅ |
| Pydantic circuit schema: Circuit, Gate, Qubit, GateType, GateParameter, GatePosition, Measurement | `backend/app/core/circuit/models.py` | ✅ |
| Simulation result schemas: BlochVector, SimulationResult, SingleQubitSimRequest/Response | `backend/app/core/simulation/results.py` | ✅ |
| Bloch vector math: bloch_from_statevector, bloch_from_density_matrix, purity, angles, label | `backend/app/core/simulation/bloch.py` | ✅ |
| Single-qubit simulation engine (13 gates via Qiskit Aer) | `backend/app/core/simulation/engine.py` | ✅ |
| REST: POST /simulation/single-qubit | `backend/app/api/routers/simulation.py` | ✅ |
| REST: POST, GET /circuit, GET /circuit/{id}/history | `backend/app/api/routers/circuit.py` | ✅ |
| REST: POST, GET /projects, GET /projects/{id}/circuits | `backend/app/api/routers/projects.py` | ✅ |
| TypeScript types: Circuit, Gate, Qubit, GateTypeName | `frontend/src/types/circuit.ts` | ✅ |
| TypeScript types: BlochVector, SimulationResult, SingleQubitSim* | `frontend/src/types/simulation.ts` | ✅ |
| Zustand simulationStore | `frontend/src/store/simulationStore.ts` | ✅ |
| Backend API client: simulateSingleQubit() | `frontend/src/api/simulationApi.ts` | ✅ |
| Coordinate utilities: qToThree, threeToQ, blochAngles, cleanZero | `frontend/src/utils/blochCoordinates.ts` | ✅ |
| State label utility: getStateLabel() | `frontend/src/utils/stateLabels.ts` | ✅ |
| Three.js Bloch sphere (extracted, React-ified) | `frontend/src/components/bloch/BlochSphereRenderer.tsx` | ✅ |
| Gate control panel + telemetry | `frontend/src/components/bloch/BlochSpherePanel.tsx` | ✅ |
| Root app layout (header + BlochSpherePanel) | `frontend/src/App.tsx` | ✅ |
| Vite proxy config (/api → :8000, /ws → :8000) | `frontend/vite.config.ts` | ✅ |
| Tailwind with ql-* design tokens | `frontend/tailwind.config.js` | ✅ |
| Docker files and docker-compose | `Dockerfile` (backend+frontend), `docker-compose.yml` | ✅ |

### ⚠️ Defined But Not Yet Implemented

| Item | Defined Where | Status |
|------|--------------|--------|
| `SimulationResult.statevector` and `entanglement_info` fields | `results.py` | Schema exists; not populated (Phase 3) |
| Multi-qubit circuit execution | `engine.py` | CNOT, CZ, SWAP, CCX in `GateType` enum but not in `_build_single_qubit_circuit()` |
| Measurement simulation | `models.py` | `Measure` in `GateType`; no Qiskit `measure()` call in engine |
| `save_mutation()` repository function | `repositories.py` | Exists and works; no backend endpoint calls it yet |
| `get_previous_snapshot()` repository function | `repositories.py` | Exists; no undo/redo endpoint exists yet |
| PATCH `/circuit/{id}` (rename circuit) | `API_DESIGN.md` | Not implemented |
| DELETE circuit/gate/qubit endpoints | `API_DESIGN.md` | Not implemented |
| Gate CRUD endpoints (POST/DELETE/PUT gates) | `API_DESIGN.md` | Not implemented |
| Qubit CRUD endpoints | `API_DESIGN.md` | Not implemented |
| Undo/redo endpoints | `API_DESIGN.md` | Not implemented |
| Circuit validation endpoint | `API_DESIGN.md` | Not implemented |
| WebSocket hub | `API_DESIGN.md` | Not implemented |
| `circuitStore.ts` Zustand store | `ARCHITECTURE.md` | Not created |
| `uiStore.ts` Zustand store | `ARCHITECTURE.md` | Not created |
| `circuitApi.ts` frontend client | `ARCHITECTURE.md` | Not created |
| Settings panel (LLM provider) | `ARCHITECTURE.md` | Skeleton planned for Phase 2 |
| React Flow circuit editor | Phase 2 scope | Not started |

### 🔑 Key Phase 1 Reusables for Phase 2

The following Phase 1 components are **directly reused** in Phase 2 without modification:

- **`BlochSphereRenderer.tsx`** — will continue rendering per-qubit Bloch spheres (connected to Phase 3 simulation data; kept as-is for now)
- **`BlochSpherePanel.tsx`** — will be replaced by the full workspace layout but can be used as a component within the right panel
- **`simulationStore.ts`** — extended or replaced with a richer store in Phase 2
- **`circuit.ts` types** — reused directly; no changes needed
- **`blochCoordinates.ts` and `stateLabels.ts`** — reused unchanged
- **All backend Pydantic models** — `Circuit`, `Gate`, `Qubit`, `GateType`, `GateParameter`, `GatePosition`, `Measurement` — all Phase 2 mutations work with these exact models
- **`repositories.py`** — extended with new repository functions (gate CRUD, undo/redo); existing functions unchanged
- **`db/models.py`** — no schema changes needed for Phase 2; `circuit_json` JSON column holds the full circuit, mutation history is already in `circuit_history`

---

## 2. Phase 2 Objectives

Build a multi-qubit quantum circuit editor that allows users to:

1. Manage qubits (add, remove, label, set initial state)
2. Browse and drag gates from a categorized gate library
3. Place gates onto qubit wires at specific circuit positions
4. Create controlled gate connections (CNOT, CZ)
5. Remove, move, and replace gates
6. Set rotation parameters for Rx, Ry, Rz gates
7. Add measurement operations
8. Undo and redo modifications (from SQLite history)
9. Inspect the circuit as structured JSON
10. See real-time structural validation feedback

**Phase 2 boundary:** circuit construction and editing only. Full quantum simulation (statevector, Bloch sphere updates from multi-qubit circuits) is Phase 3.

---

## 3. Circuit Data Model

### 3.1 Evaluation of Phase 1 Schema

The Phase 1 `Circuit` Pydantic model is **sufficient for Phase 2** without schema changes. The key fields already support multi-qubit circuits:

```python
Gate.targets: List[str]   # target qubit IDs
Gate.controls: List[str]  # control qubit IDs (empty for single-qubit)
Gate.step: int            # column position (execution order)
Gate.position: GatePosition  # column + row (visual position)
Gate.parameters: GateParameter  # theta, phi, lam
```

**What Phase 2 adds to the model is behavioral, not structural.** The only model extension needed is adding a `barrier` gate type for circuit organization.

### 3.2 Updated `GateType` Enum

One addition required: `BARRIER = "Barrier"` for circuit structure markers.

```python
class GateType(str, Enum):
    # Existing Phase 1 values remain unchanged
    H = "H"; X = "X"; Y = "Y"; Z = "Z"
    S = "S"; SDG = "Sdg"; T = "T"; TDG = "Tdg"
    SX = "SX"; SXDG = "SXdg"
    RX = "RX"; RY = "RY"; RZ = "RZ"
    CNOT = "CNOT"; CZ = "CZ"; SWAP = "SWAP"; CCX = "CCX"
    MEASURE = "Measure"
    # New in Phase 2
    BARRIER = "Barrier"   # Visual separator; not executable in Phase 2
    I = "I"               # Identity gate (no-op; useful as a placeholder)
```

The `I` (identity) gate is added as a visual placeholder that occupies a circuit position without changing state. This solves an important UX need in circuit layout.

### 3.3 Gate Support Table

| Gate | Category | Qubits | Parameters | Phase 2 Editable | Phase 2 Simulatable |
|------|---------|--------|-----------|-----------------|-------------------|
| I | Single-qubit | 1 | None | ✅ | Phase 3 |
| X | Single-qubit | 1 | None | ✅ | ✅ (Phase 1) |
| Y | Single-qubit | 1 | None | ✅ | ✅ (Phase 1) |
| Z | Single-qubit | 1 | None | ✅ | ✅ (Phase 1) |
| H | Single-qubit | 1 | None | ✅ | ✅ (Phase 1) |
| S | Phase | 1 | None | ✅ | ✅ (Phase 1) |
| Sdg | Phase | 1 | None | ✅ | ✅ (Phase 1) |
| T | Phase | 1 | None | ✅ | ✅ (Phase 1) |
| Tdg | Phase | 1 | None | ✅ | ✅ (Phase 1) |
| SX | Phase | 1 | None | ✅ | ✅ (Phase 1) |
| SXdg | Phase | 1 | None | ✅ | ✅ (Phase 1) |
| RX | Rotation | 1 | theta | ✅ | ✅ (Phase 1) |
| RY | Rotation | 1 | theta | ✅ | ✅ (Phase 1) |
| RZ | Rotation | 1 | theta | ✅ | ✅ (Phase 1) |
| CNOT | Multi-qubit | 2 (ctrl+tgt) | None | ✅ | Phase 3 |
| CZ | Multi-qubit | 2 (ctrl+tgt) | None | ✅ | Phase 3 |
| SWAP | Multi-qubit | 2 (tgt+tgt) | None | ✅ | Phase 3 |
| CCX | Multi-qubit | 3 (2ctrl+tgt) | None | ✅ | Phase 3 |
| Measure | Measurement | 1 | classical_bit | ✅ | Phase 3 |
| Barrier | Structural | n/a | None | ✅ | n/a |

**Important clarification:** Phase 2 enables editing (placing, moving, removing) all gates in this table. Simulation of multi-qubit gates (CNOT, CZ, SWAP, CCX, Measure) is Phase 3. The circuit editor does not fabricate or display quantum state data for multi-qubit operations.

### 3.4 Canonical Circuit JSON — Example Instances

**Example 1: Single-qubit circuit (H then Z)**
```json
{
  "circuit_id": "uuid-001",
  "project_id": "proj-001",
  "name": "H then Z",
  "version": 2,
  "num_qubits": 1,
  "qubits": [
    { "id": "q0", "index": 0, "label": "q[0]", "initial_state": "|0>" }
  ],
  "gates": [
    {
      "id": "g1", "type": "H", "targets": ["q0"], "controls": [],
      "parameters": {}, "step": 0, "position": {"column": 0, "row": 0},
      "validation_status": "valid", "validation_message": ""
    },
    {
      "id": "g2", "type": "Z", "targets": ["q0"], "controls": [],
      "parameters": {}, "step": 1, "position": {"column": 1, "row": 0},
      "validation_status": "valid", "validation_message": ""
    }
  ],
  "measurements": [],
  "metadata": {"author": "user", "tags": [], "description": ""}
}
```

**Example 2: Bell state circuit (H + CNOT)**
```json
{
  "circuit_id": "uuid-002",
  "num_qubits": 2,
  "qubits": [
    { "id": "q0", "index": 0, "label": "q[0]", "initial_state": "|0>" },
    { "id": "q1", "index": 1, "label": "q[1]", "initial_state": "|0>" }
  ],
  "gates": [
    {
      "id": "g1", "type": "H", "targets": ["q0"], "controls": [],
      "parameters": {}, "step": 0, "position": {"column": 0, "row": 0},
      "validation_status": "valid", "validation_message": ""
    },
    {
      "id": "g2", "type": "CNOT", "targets": ["q1"], "controls": ["q0"],
      "parameters": {}, "step": 1, "position": {"column": 1, "row": 0},
      "validation_status": "valid", "validation_message": ""
    }
  ],
  "measurements": [],
  "version": 2
}
```

**Example 3: Three-qubit GHZ circuit**
```json
{
  "num_qubits": 3,
  "qubits": [
    { "id": "q0", "index": 0, "label": "q[0]", "initial_state": "|0>" },
    { "id": "q1", "index": 1, "label": "q[1]", "initial_state": "|0>" },
    { "id": "q2", "index": 2, "label": "q[2]", "initial_state": "|0>" }
  ],
  "gates": [
    { "id": "g1", "type": "H",    "targets": ["q0"], "controls": [],       "step": 0, "position": {"column": 0, "row": 0} },
    { "id": "g2", "type": "CNOT", "targets": ["q1"], "controls": ["q0"],   "step": 1, "position": {"column": 1, "row": 0} },
    { "id": "g3", "type": "CNOT", "targets": ["q2"], "controls": ["q0"],   "step": 2, "position": {"column": 2, "row": 0} }
  ]
}
```

**Example 4: Rotation gate circuit**
```json
{
  "gates": [
    {
      "id": "g1", "type": "RX", "targets": ["q0"], "controls": [],
      "parameters": { "theta": 1.5707963 }, "step": 0,
      "position": {"column": 0, "row": 0}, "validation_status": "valid"
    },
    {
      "id": "g2", "type": "RZ", "targets": ["q0"], "controls": [],
      "parameters": { "theta": 0.7853982 }, "step": 1,
      "position": {"column": 1, "row": 0}, "validation_status": "valid"
    }
  ]
}
```

**Example 5: Measurement circuit**
```json
{
  "num_qubits": 2,
  "gates": [
    { "id": "g1", "type": "H",       "targets": ["q0"], "controls": [],     "step": 0, "position": {"column": 0, "row": 0} },
    { "id": "g2", "type": "CNOT",    "targets": ["q1"], "controls": ["q0"], "step": 1, "position": {"column": 1, "row": 0} },
    { "id": "g3", "type": "Measure", "targets": ["q0"], "controls": [],
      "parameters": {}, "step": 2, "position": {"column": 2, "row": 0} },
    { "id": "g4", "type": "Measure", "targets": ["q1"], "controls": [],
      "parameters": {}, "step": 2, "position": {"column": 2, "row": 1} }
  ],
  "measurements": [
    { "id": "m1", "qubit_id": "q0", "classical_bit": 0, "step": 2 },
    { "id": "m2", "qubit_id": "q1", "classical_bit": 1, "step": 2 }
  ]
}
```

### 3.5 Circuit Versioning

The existing versioning strategy from Phase 1 is preserved exactly:
- Every mutation increments `Circuit.version` by 1
- Every mutation stores a full snapshot in `circuit_history` via `save_mutation()`
- Version conflicts are detected by the backend: submitted version must match current version
- Undo = load `before_json` from the most recent `circuit_history` row

---

## 4. Frontend Architecture

### 4.1 New Layout Structure

Phase 2 replaces the current `App.tsx` (which renders only `BlochSpherePanel`) with a full 4-panel workspace layout. `BlochSpherePanel.tsx` and `BlochSphereRenderer.tsx` are **not modified** — they are relocated into the right panel.

```
App.tsx (new)
└── WorkspaceLayout.tsx
    ├── TopNav.tsx
    ├── LeftPanel.tsx
    │   ├── GateLibrary.tsx
    │   └── QubitManager.tsx
    ├── CentralPanel.tsx
    │   └── CircuitEditor.tsx   ← React Flow canvas
    │       ├── QubitLane.tsx   ← custom React Flow node (wire row)
    │       ├── GateNode.tsx    ← custom React Flow node (gate symbol)
    │       ├── ControlEdge.tsx ← custom React Flow edge (control-target line)
    │       └── MeasurementNode.tsx
    ├── RightPanel.tsx
    │   ├── BlochSpherePanel.tsx  (Phase 1 — preserved, adapted)
    │   └── GatePropertiesPanel.tsx
    └── BottomPanel.tsx  (validation messages + placeholder for Phase 4 agent)
```

### 4.2 New Files

The following files are **created new** in Phase 2. All paths are relative to `frontend/src/`.

#### Components

| File | Responsibility |
|------|---------------|
| `components/layout/WorkspaceLayout.tsx` | CSS grid layout: top bar + left + center + right + bottom panels |
| `components/layout/TopNav.tsx` | Project name, save status, undo/redo buttons, Add Qubit, Reset, Run (disabled in Phase 2) |
| `components/layout/LeftPanel.tsx` | Collapsible container for GateLibrary + QubitManager |
| `components/layout/RightPanel.tsx` | Container for BlochSpherePanel + GatePropertiesPanel |
| `components/layout/BottomPanel.tsx` | Expandable validation message panel; placeholder for Phase 4 agent |
| `components/circuit/CircuitEditor.tsx` | React Flow wrapper; owns nodes + edges state; handles drop events |
| `components/circuit/QubitLane.tsx` | React Flow custom node: horizontal wire with qubit label |
| `components/circuit/GateNode.tsx` | React Flow custom node: gate symbol box with label, parameter display, delete handle |
| `components/circuit/ControlEdge.tsx` | React Flow custom edge: vertical line from control dot to target gate |
| `components/circuit/MeasurementNode.tsx` | React Flow custom node: measurement symbol |
| `components/circuit/GateLibrary.tsx` | Categorized list of draggable gate sources; search input |
| `components/circuit/QubitManager.tsx` | Add qubit, remove qubit, rename qubit, set initial state dropdown |
| `components/circuit/GatePropertiesPanel.tsx` | Displays selected gate type, qubit, parameters; rotation angle editor |
| `components/circuit/ValidationPanel.tsx` | Displays validation errors and warnings with gate highlight links |

#### Stores

| File | Responsibility |
|------|---------------|
| `store/circuitStore.ts` | Canonical circuit state: Circuit object, loading status, last error |
| `store/uiStore.ts` | UI state: selected gate ID, selected qubit ID, panel visibility |

#### API Client

| File | Responsibility |
|------|---------------|
| `api/circuitApi.ts` | All circuit CRUD and mutation API calls |

### 4.3 Modified Files

| File | Change |
|------|--------|
| `src/App.tsx` | Replace `<BlochSpherePanel />` with `<WorkspaceLayout />` |
| `src/types/circuit.ts` | Add `'Barrier'` and `'I'` to `GateTypeName`; add `ValidationIssue` interface |
| `src/store/simulationStore.ts` | No change to existing fields; may add `circuitVersion` reference |

### 4.4 React Flow Quantum Circuit Strategy

React Flow is used as the rendering substrate for the circuit editor. The key implementation decisions for making React Flow behave like a quantum circuit designer (not a general node editor):

**Qubit wires as fixed-Y nodes:**
- Each qubit occupies one horizontal `QubitLane` node
- `QubitLane` nodes are locked to `y = qubitIndex * LANE_HEIGHT` (e.g. 80px per lane)
- Y-position is not draggable (enforced via `nodeDragThreshold` and `onNodeDragStop` to snap back)

**Gates as column-snapping nodes:**
- Each `GateNode` has a fixed Y matching its target qubit's lane
- Horizontal position snaps to `x = step * COLUMN_WIDTH` (e.g. 80px per column) on `onNodeDragStop`
- Columns are determined by `Gate.step` (integer, 0-based)

**Multi-qubit gates as anchored nodes:**
- A CNOT gate is a single `GateNode` placed at the target qubit's row
- A `ControlEdge` connects from the control qubit's lane to the CNOT node
- The control dot (small circle) is part of the `ControlEdge` custom renderer — it draws a vertical line from control Y to target Y and a filled circle at the control qubit's Y

**Drag-and-drop gate placement:**
- Gates in `GateLibrary` are HTML draggable elements
- `CircuitEditor` has an `onDrop` handler on the React Flow container
- On drop, the cursor X position is converted to a `step` column, the Y position determines the target qubit row
- A gate is added to the circuit store and immediately persisted to backend

**React Flow node and edge type registry:**
```typescript
const nodeTypes = {
  qubitLane:    QubitLane,
  gate:         GateNode,
  measurement:  MeasurementNode,
}
const edgeTypes = {
  controlEdge: ControlEdge,
}
```

### 4.5 Zustand Store Designs

#### `circuitStore.ts`

```typescript
interface CircuitState {
  // Data
  circuit: Circuit | null
  isLoading: boolean
  isSaving: boolean
  error: string | null
  validationIssues: ValidationIssue[]

  // Actions
  loadCircuit: (circuitId: string) => Promise<void>
  createCircuit: (name: string, numQubits: number, projectId?: string) => Promise<void>
  addGate: (gateType: GateTypeName, targetQubitId: string, step: number, controlQubitId?: string, params?: GateParameter) => Promise<void>
  removeGate: (gateId: string) => Promise<void>
  moveGate: (gateId: string, newStep: number, newTargetQubitId: string) => Promise<void>
  updateGateParams: (gateId: string, params: GateParameter) => Promise<void>
  replaceGate: (gateId: string, newGateType: GateTypeName) => Promise<void>
  addQubit: (label?: string, initialState?: InitialState) => Promise<void>
  removeQubit: (qubitId: string) => Promise<void>
  undo: () => Promise<void>
  redo: () => Promise<void>
  validateCircuit: () => Promise<void>
  setCircuit: (circuit: Circuit) => void   // used by optimistic updates / WebSocket
}
```

#### `uiStore.ts`

```typescript
interface UIState {
  selectedGateId: string | null
  selectedQubitId: string | null
  isDraggingGate: boolean
  draggingGateType: GateTypeName | null
  isLeftPanelOpen: boolean
  isRightPanelOpen: boolean
  isBottomPanelOpen: boolean
  activeCircuitId: string | null

  // Actions
  selectGate: (gateId: string | null) => void
  selectQubit: (qubitId: string | null) => void
  setDraggingGate: (gateType: GateTypeName | null) => void
  setActiveCircuit: (circuitId: string) => void
}
```

### 4.6 Data Flow in the Circuit Editor

```
User drags H gate from GateLibrary
        │
        ▼
onDrop on CircuitEditor canvas
        │
        ▼
Compute step = floor(dropX / COLUMN_WIDTH)
Compute targetQubit = qubits[floor(dropY / LANE_HEIGHT)]
        │
        ▼
circuitStore.addGate("H", targetQubit.id, step)
        │
        ▼
circuitApi.addGate(circuit_id, { gate_type, target_qubit, step, circuit_version })
        │
        ▼
Backend: validate → apply mutation → save_mutation() → update_circuit()
        │
        ▼
Backend returns: { gate_id, new_version, validation_warnings }
        │
        ▼
circuitStore.setCircuit(updatedCircuit)   [from full circuit GET]
        │
        ▼
circuitStore.validateCircuit()   [structural check]
        │
        ▼
React Flow re-renders nodes from updated circuit.gates
```

### 4.7 Optimistic vs. Server-Authoritative Updates

Phase 2 uses **server-authoritative updates** (not optimistic):
- Every mutation calls the backend first
- The store updates only after the backend confirms success
- This avoids version conflicts and stale state

The tradeoff is a small perceived latency (~50–100ms on localhost). For Phase 2 this is acceptable. Phase 4+ can add optimistic updates if needed.

---

## 5. Backend Architecture

### 5.1 New Files

| File | Responsibility |
|------|---------------|
| `backend/app/core/circuit/mutations.py` | Circuit mutation service: apply validated gate/qubit mutations, increment version, save history |
| `backend/app/core/circuit/validator.py` | Structural validation engine: returns `ValidationResult` with errors and warnings |

### 5.2 Modified Files

| File | Change |
|------|--------|
| `backend/app/core/circuit/models.py` | Add `I` and `BARRIER` to `GateType` enum; add `ValidationIssue` and `ValidationResult` Pydantic models |
| `backend/app/api/routers/circuit.py` | Add all new gate CRUD, qubit CRUD, undo/redo, validate, rename endpoints |
| `backend/app/db/repositories.py` | Add `delete_circuit()`, `save_simulation_result()`, `get_latest_simulation()` |
| `backend/app/main.py` | No router changes needed; settings router added (skeleton) |

### 5.3 Circuit Mutation Service (`mutations.py`)

This is the **single code path** through which all circuit changes flow — from both the REST API and (in Phase 5) the agent tools.

```python
class CircuitMutationService:
    def __init__(self, db: Session): ...

    def add_gate(
        self,
        circuit: Circuit,
        gate_type: GateType,
        target_qubit_id: str,
        step: int,
        control_qubit_id: Optional[str] = None,
        parameters: Optional[GateParameter] = None,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]: ...

    def remove_gate(
        self,
        circuit: Circuit,
        gate_id: str,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]: ...

    def move_gate(
        self,
        circuit: Circuit,
        gate_id: str,
        new_step: int,
        new_target_qubit_id: str,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]: ...

    def replace_gate(
        self,
        circuit: Circuit,
        gate_id: str,
        new_gate_type: GateType,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]: ...

    def update_gate_parameters(
        self,
        circuit: Circuit,
        gate_id: str,
        parameters: GateParameter,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]: ...

    def add_qubit(
        self,
        circuit: Circuit,
        label: Optional[str] = None,
        initial_state: InitialState = InitialState.ZERO,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]: ...

    def remove_qubit(
        self,
        circuit: Circuit,
        qubit_id: str,
        actor: str = "user",
    ) -> tuple[Circuit, ValidationResult]: ...

    def _apply_and_persist(
        self,
        circuit: Circuit,
        mutated_circuit: Circuit,
        action: str,
        summary: str,
        actor: str,
    ) -> Circuit: ...
```

**Contract:**
- Every method validates the proposed mutation before applying it
- If validation returns `is_valid=False`, the mutation is rejected and the original circuit is returned unchanged
- If validation returns warnings only, the mutation is applied with warnings attached
- Every successful mutation calls `save_mutation()` and `update_circuit()` through the repository

### 5.4 Circuit Validator (`validator.py`)

```python
class CircuitValidator:
    def validate(self, circuit: Circuit) -> ValidationResult: ...
    def validate_add_gate(self, circuit: Circuit, gate_type: GateType, target: str, step: int, control: Optional[str]) -> ValidationResult: ...
    def validate_remove_gate(self, circuit: Circuit, gate_id: str) -> ValidationResult: ...
    def validate_remove_qubit(self, circuit: Circuit, qubit_id: str) -> ValidationResult: ...
```

### 5.5 New Pydantic Models (added to `models.py`)

```python
class ValidationSeverity(str, Enum):
    ERROR   = "error"
    WARNING = "warning"

class ValidationIssue(BaseModel):
    code: str                    # e.g. "INVALID_QUBIT_REFERENCE"
    severity: ValidationSeverity
    gate_ids: List[str] = []
    qubit_ids: List[str] = []
    message: str
    suggestion: Optional[str] = None

class ValidationResult(BaseModel):
    is_valid: bool
    errors: List[ValidationIssue]
    warnings: List[ValidationIssue]
```

---

## 6. API Specification (Phase 2 Additions)

All new endpoints are under `/api/v1`. Version-conflict behavior: if `circuit_version` in the request does not match the stored version, return HTTP 409.

### Gate Endpoints

#### `POST /api/v1/circuit/{circuit_id}/gates`
Add a gate.

**Request:**
```json
{
  "gate_type": "CNOT",
  "target_qubit": "q1",
  "control_qubit": "q0",
  "parameters": {},
  "step": 1,
  "circuit_version": 2
}
```
**Response 200:**
```json
{ "gate_id": "uuid", "new_version": 3, "validation_warnings": [] }
```
**Errors:** 409 (version conflict), 422 (validation error with `error_code`)

---

#### `DELETE /api/v1/circuit/{circuit_id}/gates/{gate_id}`
Remove a gate.

**Request body:** `{ "circuit_version": 3 }`  
**Response 200:** `{ "new_version": 4, "removed_gate_type": "H" }`  
**Errors:** 409, 404 (gate not found)

---

#### `PUT /api/v1/circuit/{circuit_id}/gates/{gate_id}`
Replace a gate type (preserving position and step).

**Request:** `{ "new_gate_type": "S", "parameters": {}, "circuit_version": 4 }`  
**Response 200:** `{ "gate_id": "new_uuid", "new_version": 5 }`

---

#### `PATCH /api/v1/circuit/{circuit_id}/gates/{gate_id}/params`
Update gate parameters only (for Rx/Ry/Rz parameter editing).

**Request:** `{ "parameters": { "theta": 1.5707963 }, "circuit_version": 5 }`  
**Response 200:** `{ "new_version": 6 }`

---

#### `PATCH /api/v1/circuit/{circuit_id}/gates/{gate_id}/position`
Move a gate to a different step/qubit.

**Request:** `{ "new_step": 2, "new_target_qubit": "q0", "circuit_version": 6 }`  
**Response 200:** `{ "new_version": 7 }`

---

### Qubit Endpoints

#### `POST /api/v1/circuit/{circuit_id}/qubits`
Add a qubit.

**Request:** `{ "label": "ancilla", "initial_state": "|0>", "circuit_version": 7 }`  
**Response 200:** `{ "qubit_id": "q2", "new_version": 8 }`

---

#### `DELETE /api/v1/circuit/{circuit_id}/qubits/{qubit_id}`
Remove a qubit (also removes all gates referencing it).

**Request body:** `{ "circuit_version": 8 }`  
**Response 200:** `{ "new_version": 9, "removed_gates": ["g3", "g4"] }`  
**Errors:** 422 if qubit is last remaining qubit (circuit must have ≥ 1 qubit)

---

#### `PATCH /api/v1/circuit/{circuit_id}/qubits/{qubit_id}`
Update qubit label or initial state.

**Request:** `{ "label": "alice", "initial_state": "|+>", "circuit_version": 9 }`  
**Response 200:** `{ "new_version": 10 }`

---

### Circuit Metadata Endpoints

#### `PATCH /api/v1/circuit/{circuit_id}`
Update circuit name or description.

**Request:** `{ "name": "Bell State" }`  
**Response 200:** Updated circuit document

---

### Undo/Redo Endpoints

#### `POST /api/v1/circuit/{circuit_id}/undo`
Undo the last mutation by loading the `before_json` from `circuit_history`.

**Request body:** `{ "circuit_version": 10 }`  
**Response 200:** Restored Circuit document  
**Errors:** 422 if no history to undo

---

#### `POST /api/v1/circuit/{circuit_id}/redo`
Redo a previously undone mutation.

**Request body:** `{ "circuit_version": 9 }`  
**Response 200:** Re-applied Circuit document  
**Note:** Redo is tracked via a separate undo stack pointer in the session state (in-memory for Phase 2).

---

### Validation Endpoint

#### `POST /api/v1/circuit/{circuit_id}/validate`
Run the full circuit validator and return all errors and warnings.

**Response 200:**
```json
{
  "is_valid": true,
  "circuit_version": 10,
  "errors": [],
  "warnings": [
    {
      "code": "ADJACENT_INVERSE_GATES",
      "severity": "warning",
      "gate_ids": ["g1", "g2"],
      "message": "Adjacent S and S† gates cancel each other.",
      "suggestion": "Remove both gates or separate them with other operations."
    }
  ]
}
```

---

## 7. Circuit Validation Engine

### 7.1 Validation Levels

| Level | Description | Example |
|-------|-------------|---------|
| Structural Error | Circuit cannot be built or is logically broken | Control qubit = target qubit in CNOT |
| Schema Error | Required field is missing or out of range | Rx gate with no theta parameter |
| Quantum Warning | Circuit is valid but potentially unintended | X gate immediately followed by X gate |
| Informational | Not an error; contextual notes | Qubit has no gates applied |

### 7.2 Error Codes

| Code | Severity | Condition |
|------|----------|-----------|
| `INVALID_QUBIT_REFERENCE` | error | Gate references a qubit ID not in `circuit.qubits` |
| `CONTROL_EQUALS_TARGET` | error | Control and target qubit are the same |
| `MISSING_PARAMETER` | error | Rx/Ry/Rz gate has no theta parameter |
| `PARAMETER_OUT_OF_RANGE` | error | Rotation angle outside [-2π*4, 2π*4] |
| `STEP_CONFLICT` | error | Two gates on the same qubit at the same step |
| `UNSUPPORTED_GATE_TYPE` | error | Gate type not in GateType enum |
| `DUPLICATE_GATE_ID` | error | Two gates share the same ID |
| `MEASUREMENT_NOT_LAST` | warning | Measure gate is not the last operation on a qubit |
| `ADJACENT_INVERSE_GATES` | warning | X then X, S then Sdg, T then Tdg at same position |
| `CIRCUIT_EMPTY` | warning | Circuit has no gates |
| `QUBIT_IDLE` | warning | A qubit has no gates applied to it |
| `REPEATED_Z_PHASE` | warning | Multiple Z-axis phase gates without intermediate operations |
| `SWAP_SAME_QUBIT` | error | SWAP gate with both targets being the same qubit |
| `GATE_BEYOND_QUBIT_COUNT` | error | Gate references qubit index ≥ num_qubits |

### 7.3 Validation Rules for Controlled Gates

CNOT, CZ, CCX require:
1. `len(targets) == 1` (exactly one target)
2. `len(controls) == 1` for CNOT/CZ; `len(controls) == 2` for CCX
3. No qubit appears in both targets and controls
4. All referenced qubit IDs exist in `circuit.qubits`

SWAP requires:
1. `len(targets) == 2`
2. The two target qubits are different

### 7.4 Mathematical Validity vs. Intent

The validator deliberately does **not** flag mathematically valid circuits as errors because their output might differ from a user's expectation. For example:
- Two Hadamard gates in sequence (identity — valid but possibly unintended) → WARNING, not error
- A circuit with no measurement — valid; no warning
- A circuit where qubit q1 never interacts with q0 — valid; `QUBIT_IDLE` warning only

---

## 8. UI/UX Design

### 8.1 Workspace Layout

```
┌────────────────────────────────────────────────────────────────────┐
│  TopNav                                                            │
│  [QubitLab]  [My Circuit]  [•Saved]  [⟲] [⟳]  [+Qubit]  [Run ▶]│
├──────────┬──────────────────────────────────────┬──────────────────┤
│          │                                      │                  │
│  Left    │  CentralPanel — Circuit Editor       │  Right Panel     │
│  Panel   │                                      │                  │
│          │  q[0] ─────[H]─────[●]────────────  │  Bloch Sphere    │
│  Gate    │                        │             │  (Phase 1 viz)   │
│  Library │  q[1] ──────────────[X]────────────  │                  │
│          │                                      │  Gate Properties │
│  Gate    │  q[2] ──────────────────────────────  │  (selected gate) │
│  Groups  │                                      │                  │
│          │  [+] Add qubit                       │                  │
│  Qubit   │                                      │                  │
│  Manager │                                      │                  │
├──────────┴──────────────────────────────────────┴──────────────────┤
│  Bottom Panel — Validation Messages / Agent (Phase 4 placeholder)  │
│  ⚠ ADJACENT_INVERSE_GATES: S and S† gates on q[0] cancel out.     │
└────────────────────────────────────────────────────────────────────┘
```

### 8.2 Gate Library Design

Gates are organized in four collapsible groups in the left panel:

**Identity & Pauli**
`I` · `X` · `Y` · `Z`

**Clifford & Phase**
`H` · `S` · `S†` · `T` · `T†` · `√X` · `√X†`

**Rotation Gates**
`Rx(θ)` · `Ry(θ)` · `Rz(θ)`

**Multi-Qubit & Other**
`CNOT` · `CZ` · `SWAP` · `CCX` · `Measure` · `Barrier`

Each gate item:
- Shows a compact gate symbol (letter/abbreviation in a box)
- Has a tooltip with the gate's mathematical definition
- Is draggable (HTML5 drag-and-drop)
- Has a click-to-place interaction as an alternative to dragging

### 8.3 Gate Visual Representation

| Gate | Symbol | Color | Notes |
|------|--------|-------|-------|
| I | I | Gray | Identity — dashed border |
| X | X | Red | Pauli |
| Y | Y | Green | Pauli |
| Z | Z | Blue | Pauli |
| H | H | Cyan | Hadamard |
| S | S | Purple | Phase |
| Sdg | S† | Purple | |
| T | T | Indigo | |
| Tdg | T† | Indigo | |
| SX | √X | Orange | |
| SXdg | √X† | Orange | |
| RX | Rx(θ) | Orange | Shows θ value as subscript |
| RY | Ry(θ) | Orange | |
| RZ | Rz(θ) | Orange | |
| CNOT | ⊕ + • | Cyan | Target = ⊕; control = • connected by vertical line |
| CZ | Z + • | Blue | |
| SWAP | × + × | Teal | Two × symbols connected |
| CCX | ⊕ + •• | Cyan | Toffoli |
| Measure | M | Yellow | Measurement meter icon |
| Barrier | ░░ | Gray | Dashed vertical line |

### 8.4 Interaction Flows

**Placing a gate (drag-and-drop):**
1. User clicks and drags a gate from the library
2. Circuit editor shows a ghost preview snapping to column positions
3. User drops onto a qubit wire row
4. Gate appears immediately (pending backend confirmation)
5. If backend returns validation warning, gate shows yellow highlight
6. If backend returns error, gate reverts (or shows red highlight with message)

**Placing a CNOT:**
1. User drags CNOT from library
2. On first drop: gate places on target qubit row
3. A "pending control" indicator appears on the gate
4. User clicks a different qubit wire to designate the control qubit
5. The control-target connection renders as a vertical line with a filled circle on the control row

**Alternative CNOT placement (single drag):**
1. User drags CNOT from library onto target qubit row
2. A popover appears: "Select control qubit" with a list of available qubits
3. User selects — connection is drawn immediately

**Editing gate parameters (Rx/Ry/Rz):**
1. User clicks a rotation gate
2. Gate Properties panel opens in the right panel (or inline popover)
3. Angle slider + numeric input is shown
4. Changes are applied on blur or Enter key
5. Gate label updates to show the new angle (e.g. "Rx(45°)")

**Removing a gate:**
1. User selects a gate (click)
2. Presses Delete key OR clicks the × icon on the gate node
3. Confirmation not required for single gate removal
4. Backend removes the gate, version increments, circuit re-renders

**Undo/redo:**
1. User clicks ⟲ in TopNav or presses Ctrl+Z
2. Backend undo endpoint loads the previous `before_json` from `circuit_history`
3. Circuit store is updated with the restored circuit
4. React Flow re-renders all nodes from the restored state

---

## 9. SQLite Persistence Strategy

### 9.1 What Changes in Phase 2

**No schema changes required.** The Phase 1 schema (`projects`, `circuits`, `circuit_history`, `simulation_results`) is fully sufficient for Phase 2.

**New repository functions** are added to `repositories.py`:

```python
def delete_circuit(db: Session, circuit_id: str) -> None: ...
def save_simulation_result(db: Session, circuit_id: str, version: int, result_json: dict) -> SimulationResultModel: ...
def get_latest_simulation(db: Session, circuit_id: str) -> Optional[SimulationResultModel]: ...
```

### 9.2 Circuit Mutation Persistence

Every gate add/remove/move/replace triggers:
1. `save_mutation(db, circuit_id, from_v, to_v, action, actor, summary, before_json, after_json)` → writes to `circuit_history`
2. `update_circuit(db, circuit_id, new_circuit_json, new_version)` → updates `circuits.circuit_json` and `circuits.version`

This provides the full snapshot history for undo/redo.

### 9.3 Undo/Redo Implementation

**Undo:**
```python
# Find the latest history record for this circuit
record = db.query(CircuitHistoryModel).filter(
    CircuitHistoryModel.circuit_id == circuit_id,
    CircuitHistoryModel.to_version == current_version
).order_by(CircuitHistoryModel.created_at.desc()).first()

# Restore the before_json as the current circuit
restore_circuit(db, circuit_id, record.before_json, record.from_version)
```

**Redo:**
Redo requires tracking the "redo stack" — a list of `after_json` snapshots that were undone. This is tracked in-process (a simple in-memory dict keyed by `circuit_id`) for Phase 2. It resets when the user makes a new mutation after an undo.

### 9.4 Auto-Save

Every mutation is automatically persisted. There is no manual "Save" button in Phase 2 for individual gate operations — the circuit is always saved. The TopNav "Save" button saves the circuit name/description.

---

## 10. Testing Strategy

### 10.1 Backend Unit Tests (new in Phase 2)

**File:** `backend/tests/unit/test_circuit_mutations.py`

| Test | Description |
|------|-------------|
| `test_add_single_gate_increments_version` | add_gate returns circuit with version+1 |
| `test_add_gate_to_nonexistent_qubit_fails` | Returns error ValidationResult |
| `test_add_gate_persists_to_history` | circuit_history row created on add |
| `test_remove_gate_removes_from_circuit` | Gate not present in result |
| `test_remove_gate_cascades_control_connection` | Removing control gate removes dependent CNOT |
| `test_add_qubit_increments_num_qubits` | num_qubits increases by 1 |
| `test_remove_last_qubit_fails` | Returns error; circuit cannot have 0 qubits |
| `test_remove_qubit_removes_all_its_gates` | Gates referencing qubit are removed |
| `test_move_gate_to_valid_step` | Gate.step updates correctly |
| `test_replace_gate_preserves_position` | Gate position unchanged after replace |
| `test_update_rx_parameters` | theta updates in gate.parameters |

**File:** `backend/tests/unit/test_circuit_validator.py`

| Test | Description |
|------|-------------|
| `test_valid_bell_state_circuit` | No errors, no warnings |
| `test_control_equals_target_is_error` | CONTROL_EQUALS_TARGET error |
| `test_invalid_qubit_reference_is_error` | INVALID_QUBIT_REFERENCE error |
| `test_missing_rx_parameter_is_error` | MISSING_PARAMETER error |
| `test_step_conflict_is_error` | STEP_CONFLICT error |
| `test_adjacent_x_gates_is_warning` | ADJACENT_INVERSE_GATES warning |
| `test_empty_circuit_is_warning` | CIRCUIT_EMPTY warning |
| `test_idle_qubit_is_warning` | QUBIT_IDLE warning |
| `test_measurement_not_last_is_warning` | MEASUREMENT_NOT_LAST warning |
| `test_valid_circuit_with_warnings_is_valid` | is_valid=True with warnings |

### 10.2 Backend Integration Tests (new in Phase 2)

**File:** `backend/tests/integration/test_circuit_mutations_api.py`

| Test | Description |
|------|-------------|
| `test_add_gate_endpoint_returns_new_version` | POST /circuit/{id}/gates 200 |
| `test_add_gate_version_conflict_returns_409` | Submit stale version → 409 |
| `test_remove_gate_endpoint` | DELETE /circuit/{id}/gates/{gid} 200 |
| `test_add_qubit_endpoint` | POST /circuit/{id}/qubits 200 |
| `test_remove_qubit_endpoint` | DELETE /circuit/{id}/qubits/{qid} 200 |
| `test_undo_endpoint_restores_previous_state` | POST /circuit/{id}/undo restores |
| `test_validate_endpoint_returns_errors` | POST /circuit/{id}/validate with invalid circuit |
| `test_validate_endpoint_returns_warnings` | Adjacent X gates → warning only |
| `test_full_bell_state_build` | Create circuit, add H, add CNOT, validate → no errors |

### 10.3 Frontend Tests (new in Phase 2)

**File:** `frontend/src/store/circuitStore.test.ts`

Tests that the Zustand store correctly updates after API responses.

**File:** `frontend/src/components/circuit/GateNode.test.tsx`

| Test | Description |
|------|-------------|
| `test_renders_gate_symbol` | Gate label visible |
| `test_shows_validation_error_styling` | Red border when validation_status=error |
| `test_shows_parameter_on_rotation_gate` | Rx(90°) label visible |
| `test_delete_button_calls_remove` | × click triggers removeGate |

**File:** `frontend/src/components/circuit/GateLibrary.test.tsx`

| Test | Description |
|------|-------------|
| `test_renders_all_gate_groups` | All 4 groups visible |
| `test_gate_count_matches_catalog` | Correct number of gate items |
| `test_search_filters_gates` | Input filters visible gates |

### 10.4 End-to-End Tests (Playwright)

**File:** `e2e/phase2_circuit_editor.spec.ts`

| Test | Circuit Built | Expected Outcome |
|------|--------------|-----------------|
| `single_qubit_x_gate` | X on q[0] | X gate visible on wire; persists on reload |
| `single_qubit_hadamard` | H on q[0] | H gate visible; state label shows \|+⟩ in Bloch sphere (from Phase 1 sim) |
| `bell_state_structure` | H on q[0] + CNOT q[0]→q[1] | Both gates visible; CNOT control line visible; no validation errors |
| `three_qubit_ghz` | H + CNOT(q0→q1) + CNOT(q0→q2) | Three qubits; two CNOT connections |
| `rotation_gate_parameter` | Rx(45°) on q[0] | Gate shows "45°"; backend stores theta=0.7854 |
| `invalid_cnot_control_target` | CNOT with control=q0 and target=q0 | Validation error shown; gate highlighted red |
| `undo_removes_last_gate` | Add H then undo | H gate removed; version decremented |
| `persist_across_reload` | Build Bell state; reload page | Circuit still present |

### 10.5 Acceptance Criteria

| Criterion | Test |
|-----------|------|
| User can create a 2-qubit circuit with H and CNOT | `bell_state_structure` E2E |
| User can drag and place any gate from the library | All gate group renders + drag tests |
| User can remove a gate by clicking it | `test_delete_button_calls_remove` |
| User can undo and redo placements from SQLite history | `test_undo_endpoint_restores_previous_state` |
| CNOT displays with correct control-target connection | `bell_state_structure` E2E |
| Circuit JSON is validated on both frontend and backend | `test_validate_endpoint_*` tests |
| Circuit persists across page refresh | `persist_across_reload` E2E |
| Rotation gate parameter editing works | `rotation_gate_parameter` E2E |
| Invalid control-target configuration is detected | `invalid_cnot_control_target` E2E |

---

## 11. Gate Library Specification

### 11.1 Gate Catalog (complete)

```typescript
export const GATE_CATALOG: GateCatalogEntry[] = [
  // Identity & Pauli
  { type: 'I',    label: 'I',    group: 'Identity & Pauli', description: 'Identity — no operation', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'X',    label: 'X',    group: 'Identity & Pauli', description: 'Pauli-X — bit flip', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'Y',    label: 'Y',    group: 'Identity & Pauli', description: 'Pauli-Y', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'Z',    label: 'Z',    group: 'Identity & Pauli', description: 'Pauli-Z — phase flip', numTargets: 1, numControls: 0, hasParams: false },
  // Clifford & Phase
  { type: 'H',    label: 'H',    group: 'Clifford & Phase', description: 'Hadamard — creates superposition', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'S',    label: 'S',    group: 'Clifford & Phase', description: 'S gate — Z^(1/2)', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'Sdg',  label: 'S†',   group: 'Clifford & Phase', description: 'S-dagger — Z^(-1/2)', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'T',    label: 'T',    group: 'Clifford & Phase', description: 'T gate — Z^(1/4)', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'Tdg',  label: 'T†',   group: 'Clifford & Phase', description: 'T-dagger — Z^(-1/4)', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'SX',   label: '√X',   group: 'Clifford & Phase', description: 'Square root of X', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'SXdg', label: '√X†',  group: 'Clifford & Phase', description: 'Inverse square root of X', numTargets: 1, numControls: 0, hasParams: false },
  // Rotation
  { type: 'RX',   label: 'Rx(θ)', group: 'Rotation', description: 'Rotation around X axis', numTargets: 1, numControls: 0, hasParams: true, defaultTheta: Math.PI / 2 },
  { type: 'RY',   label: 'Ry(θ)', group: 'Rotation', description: 'Rotation around Y axis', numTargets: 1, numControls: 0, hasParams: true, defaultTheta: Math.PI / 2 },
  { type: 'RZ',   label: 'Rz(θ)', group: 'Rotation', description: 'Rotation around Z axis', numTargets: 1, numControls: 0, hasParams: true, defaultTheta: Math.PI / 2 },
  // Multi-qubit
  { type: 'CNOT', label: 'CNOT', group: 'Multi-Qubit', description: 'Controlled-NOT', numTargets: 1, numControls: 1, hasParams: false },
  { type: 'CZ',   label: 'CZ',   group: 'Multi-Qubit', description: 'Controlled-Z', numTargets: 1, numControls: 1, hasParams: false },
  { type: 'SWAP', label: 'SWAP', group: 'Multi-Qubit', description: 'SWAP two qubits', numTargets: 2, numControls: 0, hasParams: false },
  { type: 'CCX',  label: 'CCX',  group: 'Multi-Qubit', description: 'Toffoli gate', numTargets: 1, numControls: 2, hasParams: false },
  // Other
  { type: 'Measure', label: 'M', group: 'Measure & Structure', description: 'Measure qubit', numTargets: 1, numControls: 0, hasParams: false },
  { type: 'Barrier', label: '░', group: 'Measure & Structure', description: 'Circuit barrier', numTargets: 0, numControls: 0, hasParams: false },
]
```

---

## 12. Implementation Milestones

Phase 2 is broken into 5 sequentially dependent milestones. Each milestone is independently testable and deployable.

---

### Milestone 2-A: Backend Mutation Infrastructure

**Objective:** Build the backend foundation for circuit mutations that all other milestones depend on.

**Files Created/Modified:**
- `backend/app/core/circuit/mutations.py` (new)
- `backend/app/core/circuit/validator.py` (new)
- `backend/app/core/circuit/models.py` (add `I`, `Barrier` to enum; add `ValidationIssue`, `ValidationResult`)
- `backend/app/db/repositories.py` (add `delete_circuit`, `save_simulation_result`, `get_latest_simulation`)
- `backend/app/api/routers/circuit.py` (add all gate/qubit/undo/validate endpoints)
- `backend/tests/unit/test_circuit_mutations.py` (new)
- `backend/tests/unit/test_circuit_validator.py` (new)
- `backend/tests/integration/test_circuit_mutations_api.py` (new)

**Dependencies:** Phase 1 complete (models, repositories, circuit router all exist)

**Expected Output:**
- All gate CRUD endpoints functional (`/circuit/{id}/gates`, `/circuit/{id}/qubits`, etc.)
- Undo/redo endpoints functional
- Validation endpoint functional
- Mutation service persists to SQLite correctly

**Acceptance Criteria:**
- All backend unit tests pass (new + existing)
- All backend integration tests pass (new + existing)
- POST `/circuit/{id}/gates` with H gate on q0 → version increments and circuit_history row created
- POST `/circuit/{id}/validate` on Bell state circuit → `{"is_valid": true, "errors": []}`
- POST `/circuit/{id}/undo` → circuit reverts to previous version

---

### Milestone 2-B: Workspace Layout

**Objective:** Replace the Phase 1 single-panel layout with the full 4-panel workspace shell. The Phase 1 Bloch sphere is preserved in the right panel.

**Files Created/Modified:**
- `frontend/src/App.tsx` (replace `<BlochSpherePanel />` with `<WorkspaceLayout />`)
- `frontend/src/components/layout/WorkspaceLayout.tsx` (new)
- `frontend/src/components/layout/TopNav.tsx` (new)
- `frontend/src/components/layout/LeftPanel.tsx` (new)
- `frontend/src/components/layout/RightPanel.tsx` (new — contains BlochSpherePanel)
- `frontend/src/components/layout/BottomPanel.tsx` (new — validation messages placeholder)
- `frontend/src/store/uiStore.ts` (new)

**Dependencies:** Milestone 2-A

**Expected Output:**
- 4-panel workspace visible in browser
- Phase 1 Bloch sphere rendered in right panel
- TopNav shows project name, undo/redo buttons (non-functional in this milestone)
- Responsive layout on ≥ 1024px screen

**Acceptance Criteria:**
- `npm run dev` opens the workspace layout without errors
- BlochSpherePanel is accessible from the right panel
- Layout is visually correct with no console errors

---

### Milestone 2-C: Circuit Editor Canvas (React Flow)

**Objective:** Implement the React Flow circuit editor with qubit wires, gate placement, and static visualization (no backend calls yet).

**Files Created/Modified:**
- `frontend/src/components/circuit/CircuitEditor.tsx` (new)
- `frontend/src/components/circuit/QubitLane.tsx` (new)
- `frontend/src/components/circuit/GateNode.tsx` (new)
- `frontend/src/components/circuit/ControlEdge.tsx` (new)
- `frontend/src/components/circuit/MeasurementNode.tsx` (new)
- `frontend/src/store/circuitStore.ts` (new)
- `frontend/src/types/circuit.ts` (add `'Barrier'`, `'I'`; add `ValidationIssue`)
- `frontend/package.json` (add `reactflow` dependency)

**Dependencies:** Milestone 2-B

**Expected Output:**
- Circuit editor renders qubit wires from `circuit.qubits`
- Gates rendered as custom React Flow nodes
- CNOT renders with vertical control-target line (ControlEdge)
- Gate column snapping works on drag

**Acceptance Criteria:**
- A 2-qubit Bell state circuit loaded from the backend renders correctly in the editor
- CNOT control-target line is visible
- Dragging a gate to a new column snaps to integer positions
- Gate selection highlights the node

---

### Milestone 2-D: Gate Library + Full Mutation Interactions

**Objective:** Connect the gate library, mutation API, undo/redo, and all editing interactions.

**Files Created/Modified:**
- `frontend/src/components/circuit/GateLibrary.tsx` (new)
- `frontend/src/components/circuit/QubitManager.tsx` (new)
- `frontend/src/components/circuit/GatePropertiesPanel.tsx` (new)
- `frontend/src/api/circuitApi.ts` (new)
- `frontend/src/store/circuitStore.ts` (complete all action implementations)
- `frontend/src/components/layout/TopNav.tsx` (wire up undo/redo buttons)

**Dependencies:** Milestones 2-A and 2-C

**Expected Output:**
- User can drag a gate from the library and drop it onto a qubit wire
- Gate appears in the editor and is persisted to SQLite
- User can delete a gate with Delete key or × icon
- Undo/Redo buttons work and restore circuit from SQLite
- Rotation parameter panel allows editing θ for Rx/Ry/Rz

**Acceptance Criteria:**
- All Phase 2 E2E tests pass for drag-and-drop, deletion, and undo
- Bell state can be built by dragging H then CNOT onto the editor
- Page refresh shows the saved circuit

---

### Milestone 2-E: Validation Feedback and Circuit Validation Panel

**Objective:** Surface validation errors and warnings in the UI with gate-level highlighting.

**Files Created/Modified:**
- `frontend/src/components/circuit/ValidationPanel.tsx` (new)
- `frontend/src/components/layout/BottomPanel.tsx` (integrate ValidationPanel)
- `frontend/src/store/circuitStore.ts` (add `validationIssues` field + `validateCircuit` action)

**Dependencies:** Milestone 2-D

**Expected Output:**
- After every mutation, validation runs automatically
- Gates with validation errors show a red border
- Gates with warnings show a yellow border
- Bottom panel lists all validation messages with gate references
- Clicking a validation message highlights the relevant gate in the editor

**Acceptance Criteria:**
- CNOT with control=target shows red border and error in validation panel
- Adjacent X gates shows yellow border and warning
- Valid Bell state shows no highlights and clean validation panel
- All frontend validation tests pass

---

## 13. Risks and Mitigations

| Risk | Likelihood | Mitigation |
|------|-----------|-----------|
| React Flow node locking insufficient for strict quantum wire layout | Medium | Implement custom `onNodeDragStop` to enforce column+row snapping; test before proceeding to Milestone 2-D |
| CNOT control-target edge routing complex to implement in React Flow | Medium | Use React Flow `EdgeProps` with custom SVG path; the vertical line + circle is geometrically simple |
| `reactflow` package adds significant bundle size | Low | React Flow core is ~100KB gzipped; acceptable |
| Redo stack lost on backend restart | Low | Acceptable for Phase 2; in-memory redo stack is sufficient. Phase 6 can persist it |
| Rotation parameter input UX is cumbersome | Low | Provide both a numeric text field and a slider in GatePropertiesPanel |
| SQLAlchemy JSON column update detection | Medium | SQLAlchemy may not detect in-place JSON mutations; use `flag_modified(circuit, 'circuit_json')` or reassign the field |

---

## 14. Files That Must Not Be Changed

The following Phase 1 files are **stable foundations** that Phase 2 must not modify (unless a specific Milestone task explicitly requires it):

| File | Reason |
|------|--------|
| `backend/app/core/simulation/engine.py` | Phase 2 does not expand simulation; that is Phase 3 |
| `backend/app/core/simulation/bloch.py` | No changes to Bloch vector math |
| `backend/app/core/simulation/results.py` | No changes to result schemas |
| `frontend/src/components/bloch/BlochSphereRenderer.tsx` | Reused unchanged in right panel |
| `frontend/src/utils/blochCoordinates.ts` | Pure functions; no changes needed |
| `frontend/src/utils/stateLabels.ts` | Pure functions; no changes needed |
| `backend/app/db/migrations/versions/0001_initial_schema.py` | No schema changes in Phase 2 |

---

## 15. Definition of Done

Phase 2 is complete when all of the following are true:

- [ ] All backend unit tests pass (Phase 1 + Phase 2 new tests)
- [ ] All backend integration tests pass (Phase 1 + Phase 2 new tests)
- [ ] All frontend utility tests pass (Phase 1 unchanged)
- [ ] All new frontend component tests pass
- [ ] All Phase 2 E2E Playwright tests pass
- [ ] Bell state circuit can be built by manual drag-and-drop
- [ ] Bell state circuit persists across browser reload
- [ ] Undo/redo works with correct SQLite snapshot restoration
- [ ] Invalid CNOT (control=target) is visually highlighted with an error
- [ ] All 13 original Phase 1 gates are still functional in the Bloch sphere panel
- [ ] No TypeScript type errors (`npm run build` succeeds)
- [ ] No Python type errors (backend imports cleanly)
- [ ] `PHASE_2_ARCHITECTURE.md` document created

---

## 16. New npm Dependency

One new npm package is required:

| Package | Version | Purpose | License | Cost |
|---------|---------|---------|---------|------|
| `@xyflow/react` | ^12.x | React Flow quantum circuit canvas | MIT | Free |

The package was formerly named `reactflow`. The current name is `@xyflow/react` (v12+). It is free, open-source, and has no paid tier requirements.

No other frontend dependencies are introduced.

No backend dependencies are introduced.

---

## 17. Summary of Changes vs. Phase 1

| Area | Phase 1 State | Phase 2 Adds |
|------|--------------|-------------|
| `App.tsx` layout | Single panel (Bloch sphere only) | 4-panel workspace |
| Backend gate CRUD | Not present | Full CRUD endpoints |
| Backend undo/redo | Infrastructure ready; no endpoints | Undo/redo endpoints |
| Backend validation | Not present | Validation endpoint + engine |
| Circuit mutation service | Not present | `mutations.py` |
| Frontend circuit store | Not present | `circuitStore.ts` |
| Frontend circuit editor | Not present | React Flow editor |
| Zustand stores | `simulationStore` only | + `circuitStore`, `uiStore` |
| Gate library | Dropdown in Bloch panel | Full categorized library |
| Multi-qubit gate support | Defined in types; not editable | Editable in circuit editor |
| SQLite schema | Tables exist; only circuit CRUD | Same schema; more mutations recorded |
