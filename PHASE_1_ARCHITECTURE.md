# QubitLab — Phase 1 Architecture

> **Phase:** 1 — Foundation, Persistence, and Single-Qubit Simulator Integration  
> **Status:** ✅ Implemented and tested  
> **Date:** 2026-12-01  
> **Python:** 3.14.5 · **Node:** 20+ · **Qiskit:** 2.6.2 · **Qiskit Aer:** 0.18.4

---

## 1. Phase 1 Objectives

Phase 1 establishes the complete engineering foundation of QubitLab. Every subsequent phase builds on top of it without replacing it.

Specific objectives:

1. Create the monorepo directory structure for frontend and backend.
2. Configure the React/TypeScript/Vite/Tailwind CSS frontend.
3. Configure the Python/FastAPI/SQLAlchemy/SQLite backend.
4. Extract the Three.js Bloch sphere from `index 1.html` into a reusable React component.
5. Implement the Qiskit Aer simulation engine for single-qubit states.
6. Prove the full data pipeline: **user selects gate → backend executes Qiskit circuit → Bloch vector returned → React component renders animated result.**
7. Establish SQLite persistence from day one so circuit state survives backend restarts.
8. Write tests that validate all 13 original gates from `index 1.html` against theoretical Bloch vector predictions.

---

## 2. What Was Built

### 2.1 Deliverables

| Deliverable | Location | Status |
|------------|---------|--------|
| Vite + React + TypeScript + Tailwind project | `frontend/` | ✅ Done |
| FastAPI backend with SQLite | `backend/` | ✅ Done |
| SQLAlchemy ORM models + Alembic migrations | `backend/app/db/` | ✅ Done |
| DB-agnostic repository layer | `backend/app/db/repositories.py` | ✅ Done |
| Pydantic circuit and simulation schemas | `backend/app/core/` | ✅ Done |
| Qiskit simulation engine | `backend/app/core/simulation/engine.py` | ✅ Done |
| Bloch vector math module | `backend/app/core/simulation/bloch.py` | ✅ Done |
| REST API endpoints | `backend/app/api/routers/` | ✅ Done |
| `BlochSphereRenderer.tsx` (extracted Three.js) | `frontend/src/components/bloch/` | ✅ Done |
| `BlochSpherePanel.tsx` (gate controls + telemetry) | `frontend/src/components/bloch/` | ✅ Done |
| Coordinate utilities (`blochCoordinates.ts`) | `frontend/src/utils/` | ✅ Done |
| State label utilities (`stateLabels.ts`) | `frontend/src/utils/` | ✅ Done |
| Zustand simulation store | `frontend/src/store/simulationStore.ts` | ✅ Done |
| Backend simulation API client | `frontend/src/api/simulationApi.ts` | ✅ Done |
| TypeScript types | `frontend/src/types/` | ✅ Done |
| Backend unit tests (29 tests) | `backend/tests/unit/` | ✅ All pass |
| Backend integration tests (9 tests) | `backend/tests/integration/` | ✅ All pass |
| Frontend utility tests (13 tests) | `frontend/src/utils/*.test.ts` | ✅ All pass |
| Docker files | `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` | ✅ Done |
| README with startup instructions | `README.md` | ✅ Done |

### 2.2 Test Results

```
Backend:  38 / 38 tests pass  (29 unit + 9 integration)
Frontend: 13 / 13 tests pass  (utility math and state label tests)
Total:    51 / 51 tests pass
```

---

## 3. Data Flow Architecture

The complete data pipeline implemented in Phase 1:

```
User selects gate in BlochSpherePanel
            │
            ▼
simulateSingleQubit() called (simulationApi.ts)
            │
            ▼  POST /api/v1/simulation/single-qubit
FastAPI simulation router (simulation.py)
            │
            ▼
simulate_single_qubit() (engine.py)
  ┌─────────────────────────────────────────────┐
  │  Convert initial Bloch vector → statevector  │
  │  Build Qiskit QuantumCircuit for gate        │
  │  Evolve: Statevector.evolve(circuit)         │
  │  Extract resulting statevector               │
  │  Compute Bloch vector from statevector       │
  │  Compute θ, φ, state label, purity          │
  └─────────────────────────────────────────────┘
            │
            ▼  SingleQubitSimResponse (Pydantic)
FastAPI returns JSON response
            │
            ▼
useSimulationStore.setResult() (Zustand)
            │
            ▼
BlochSphereRenderer receives new blochVector prop
            │
            ▼
React useEffect detects prop change
  ┌─────────────────────────────────────────────┐
  │  Compute rotation axis and angle            │
  │  Start animation loop (requestAnimationFrame)│
  │  Animate state arrow with cubic ease        │
  │  Draw rotation axis (dashed line)           │
  │  Draw rotation trail (BufferGeometry)       │
  └─────────────────────────────────────────────┘
            │
            ▼
Telemetry panel updates reactively from Zustand store
```

---

## 4. Component Architecture

### 4.1 Frontend Components (Phase 1)

```
App.tsx
└── BlochSpherePanel.tsx
    ├── [Left panel]
    │   ├── Gate selector <select> (13 gates)
    │   ├── Apply Gate <button> → calls simulateSingleQubit()
    │   ├── Rotation angle <input type="range"> (−360° to +360°, step 15°)
    │   ├── Reset <button> → resets Zustand store to |0⟩
    │   ├── Error display (if simulation fails)
    │   └── Telemetry panel
    │       ├── State label
    │       ├── Bloch vector (x, y, z)
    │       ├── Angles (θ, φ)
    │       ├── Purity
    │       └── Last gate applied
    └── [Main area]
        └── BlochSphereRenderer.tsx  ← Three.js viewport
            ├── THREE.SphereGeometry  (translucent)
            ├── THREE.MeshBasicMaterial  (wireframe)
            ├── 3× equatorial rings
            ├── 6× axis arrows (±X, ±Y, ±Z)
            ├── 6× axis label sprites (canvas texture)
            ├── THREE.ArrowHelper  (state vector, yellow)
            ├── THREE.Line  (rotation axis, dashed cyan)
            ├── THREE.Line  (rotation trail, yellow-green)
            └── OrbitControls  (drag + zoom)
```

### 4.2 Zustand Store (Phase 1)

**[`simulationStore.ts`](frontend/src/store/simulationStore.ts)** holds:

| Field | Type | Description |
|-------|------|-------------|
| `blochVector` | `{x,y,z}` | Current Bloch vector (drives Three.js arrow) |
| `thetaDeg` | `number` | Polar angle in degrees |
| `phiDeg` | `number` | Azimuthal angle in degrees |
| `stateLabel` | `string` | Named state label (e.g. `\|+⟩ (+X)`) |
| `purity` | `number` | Tr(ρ²) — 1.0 for pure, 0.5 for maximally mixed |
| `isMixed` | `boolean` | True when purity < 0.9999 |
| `lastGate` | `string` | Display name of last applied gate |
| `isSimulating` | `boolean` | True while API call is in flight |
| `error` | `string \| null` | Error message from last failed call |

Initial state: `blochVector = {0, 0, 1}` → |0⟩ north pole.

### 4.3 Backend Modules (Phase 1)

```
app/
├── main.py               FastAPI app, CORS, lifespan (creates SQLite tables on startup)
├── config.py             Pydantic Settings — reads .env
│
├── api/routers/
│   ├── simulation.py     POST /api/v1/simulation/single-qubit
│   ├── circuit.py        POST/GET /api/v1/circuit, GET history
│   └── projects.py       POST/GET /api/v1/projects
│
├── core/
│   ├── circuit/models.py Pydantic: Circuit, Gate, Qubit, GateType, etc.
│   └── simulation/
│       ├── engine.py     simulate_single_qubit() — Qiskit Aer wrapper
│       ├── bloch.py      Bloch vector math (density matrix formulas)
│       └── results.py    Pydantic: SingleQubitSimRequest/Response, SimulationResult
│
└── db/
    ├── database.py       SQLAlchemy engine + WAL mode + get_db() dependency
    ├── models.py         ORM: ProjectModel, CircuitModel, CircuitHistoryModel, SimulationResultModel
    ├── repositories.py   DB-agnostic CRUD functions (migration seam)
    └── migrations/       Alembic env.py + initial schema revision 0001
```

---

## 5. Quantum Simulation Engine

### 5.1 Mathematical Foundation

All quantum calculations are performed by **Qiskit + Qiskit Aer**. The LLM is never involved in numerical computation.

**Statevector representation:**

A single qubit in state |ψ⟩ = α|0⟩ + β|1⟩ is stored as a complex 2-vector `[α, β]` where |α|² + |β|² = 1.

**Bloch vector derivation from statevector** (`bloch.py`):

```
r_x = 2 · Re(α* · β)
r_y = 2 · Im(α* · β)
r_z = |α|² − |β|²
```

This is equivalent to computing the density matrix ρ = |ψ⟩⟨ψ| and reading:

```
r_x = 2 · Re(ρ₀₁)
r_y = 2 · Im(ρ₀₁)
r_z = ρ₀₀ − ρ₁₁
```

The density matrix form is used in Phase 3 for entangled multi-qubit states (via `partial_trace`), where individual qubits no longer have pure states.

**Purity:**

```
Purity = Tr(ρ²) = 0.5 · (1 + |r|²)

Pure state:            |r| = 1  →  Purity = 1.0
Maximally mixed state: |r| = 0  →  Purity = 0.5
```

**Polar and azimuthal angles:**

```
θ = arccos(r_z)              [0°, 180°]
φ = atan2(r_y, r_x)          [−180°, 180°]
```

**Initial state reconstruction from Bloch vector** (for chained gate calls):

```
θ from |r|: θ = arccos(r_z)
φ from XY:  φ = atan2(r_y, r_x)

|ψ⟩ = cos(θ/2)|0⟩ + e^{iφ} · sin(θ/2)|1⟩
```

### 5.2 Gate Catalog

All 13 gates from the original `index 1.html` are supported, now implemented via Qiskit gate operations:

| Gate | Qiskit Method | Bloch Effect (theoretical) |
|------|--------------|---------------------------|
| X | `qc.x(0)` | 180° rotation around X axis |
| Y | `qc.y(0)` | 180° rotation around Y axis |
| Z | `qc.z(0)` | 180° rotation around Z axis |
| H | `qc.h(0)` | 180° rotation around X+Z axis |
| S | `qc.s(0)` | 90° rotation around Z axis |
| S† | `qc.sdg(0)` | −90° rotation around Z axis |
| T | `qc.t(0)` | 45° rotation around Z axis |
| T† | `qc.tdg(0)` | −45° rotation around Z axis |
| √X | `qc.sx(0)` | 90° rotation around X axis |
| √X† | `qc.sxdg(0)` | −90° rotation around X axis |
| Rx(θ) | `qc.rx(θ, 0)` | θ rotation around X axis |
| Ry(θ) | `qc.ry(θ, 0)` | θ rotation around Y axis |
| Rz(θ) | `qc.rz(θ, 0)` | θ rotation around Z axis |

### 5.3 Simulation Flow in `engine.py`

```python
def simulate_single_qubit(request: SingleQubitSimRequest) -> SingleQubitSimResponse:
    # 1. Reconstruct initial statevector from Bloch vector (pure state)
    init_sv = _bloch_to_statevector(request.initial_bloch_vector)

    # 2. Build a 1-qubit Qiskit QuantumCircuit for the requested gate
    gate_circuit = _build_single_qubit_circuit(request.gate_type, request.parameters)

    # 3. Evolve the initial state through the circuit
    final_state = Statevector(init_sv).evolve(gate_circuit)

    # 4. Compute Bloch vector from the resulting statevector
    bv = bloch_from_statevector(np.array(final_state.data))

    # 5. Assemble response (angles, label, purity)
    return SingleQubitSimResponse(bloch_vector=bv, ...)
```

---

## 6. Database Architecture

### 6.1 Strategy

SQLite is used from Phase 1 as the embedded, zero-infrastructure database. No separate database process is required. The database file is located at `backend/data/qubitlab.db` and is created automatically on first startup.

**WAL mode** is enabled to allow concurrent reads alongside writes — important for future WebSocket use.

### 6.2 ORM Models

```
projects
  ├── project_id  TEXT  PK
  ├── name        TEXT
  ├── created_at  DATETIME
  └── updated_at  DATETIME

circuits
  ├── circuit_id   TEXT  PK
  ├── project_id   TEXT  FK → projects
  ├── name         TEXT
  ├── version      INTEGER
  ├── circuit_json JSON   ← Full Circuit Pydantic dict
  ├── created_at   DATETIME
  └── updated_at   DATETIME

circuit_history
  ├── mutation_id   TEXT  PK
  ├── circuit_id    TEXT  FK → circuits
  ├── from_version  INTEGER
  ├── to_version    INTEGER
  ├── action        TEXT
  ├── actor         TEXT   ("user" | "agent")
  ├── summary       TEXT
  ├── before_json   JSON   ← Full circuit snapshot before mutation
  ├── after_json    JSON   ← Full circuit snapshot after mutation
  └── created_at    DATETIME

simulation_results
  ├── simulation_id   TEXT  PK
  ├── circuit_id      TEXT  FK → circuits
  ├── circuit_version INTEGER
  ├── result_json     JSON
  └── simulated_at    DATETIME
```

### 6.3 Repository Layer (Migration Seam)

[`repositories.py`](backend/app/db/repositories.py) is the only file that constructs SQL queries. All business logic calls repository functions, never raw SQL. Switching to PostgreSQL in Phase 6 requires:

1. Change `DATABASE_URL` in `.env` to a PostgreSQL connection string
2. Run `alembic upgrade head`
3. No other code changes

---

## 7. API Endpoints (Phase 1)

### `GET /health`
```json
{ "status": "ok", "phase": 1 }
```

### `POST /api/v1/simulation/single-qubit`

Apply a single gate and return the resulting Bloch state.

**Request:**
```json
{
  "gate_type": "H",
  "parameters": {},
  "initial_bloch_vector": { "x": 0.0, "y": 0.0, "z": 1.0 }
}
```

**Response:**
```json
{
  "bloch_vector": { "x": 1.0, "y": 0.0, "z": 0.0 },
  "theta_deg": 90.0,
  "phi_deg": 0.0,
  "state_label": "|+⟩ (+X)",
  "purity": 1.0,
  "is_mixed": false
}
```

### `POST /api/v1/circuit`

Create and persist a new circuit in SQLite.

**Request:** `{ "name": "Bell State", "num_qubits": 2 }`  
**Response:** Full `Circuit` JSON (201 Created)

### `GET /api/v1/circuit/{circuit_id}`

Retrieve a persisted circuit by ID.

### `GET /api/v1/circuit/{circuit_id}/history`

Return the mutation history for a circuit.

### `POST /api/v1/projects`
### `GET /api/v1/projects`
### `GET /api/v1/projects/{project_id}/circuits`

Interactive Swagger UI: **http://localhost:8000/docs**

---

## 8. Frontend Coordinate System

The existing `index 1.html` used a custom coordinate mapping between quantum convention and Three.js. This mapping is preserved exactly in [`blochCoordinates.ts`](frontend/src/utils/blochCoordinates.ts):

| Quantum axis | Three.js axis | Physical meaning |
|-------------|--------------|-----------------|
| +Z | +Y (up) | \|0⟩ north pole |
| −Z | −Y (down) | \|1⟩ south pole |
| +X | +X (right) | \|+⟩ |
| +Y | −Z (depth) | \|+i⟩ |

```typescript
// quantum (x, y, z) → Three.js (x, z, -y)
function qToThree(q: Vec3): Vec3 {
  return { x: q.x, y: q.z, z: -q.y }
}
```

---

## 9. What Was Extracted from `index 1.html`

| Original | Extracted to | Changes |
|----------|-------------|---------|
| Three.js scene setup (sphere, rings, arrows) | `BlochSphereRenderer.tsx` | Wrapped in `useEffect`; Three.js upgraded from r128 CDN to npm `0.168.0` |
| `qToThree` / `threeToQ` coordinate mapping | `blochCoordinates.ts` | Extracted as pure functions; added `blochAngles` and `cleanZero` |
| State label recognition (`|0⟩`, `|+⟩`, etc.) | `stateLabels.ts` | Extracted as pure function; tolerance-based matching |
| `updateTelemetry()` DOM manipulation | Reactive Zustand store → component props | No more direct DOM writes |
| Gate `GATES` object (axis + angle per gate) | `engine.py` GATE_CATALOG | Now drives actual Qiskit gate selection, not geometric rotation |
| UI panel (dropdown, slider, buttons) | `BlochSpherePanel.tsx` | Rewritten as React component; design language preserved |
| CSS design language (slate, `#38bdf8`) | `tailwind.config.js` custom colors | Codified as Tailwind tokens |
| Animation loop (ease-in-out rotation) | `BlochSphereRenderer.tsx` `useEffect` | Encapsulated in React lifecycle |

**Key architectural change:** In `index 1.html`, gate operations directly rotated the 3D Bloch vector geometrically. In Phase 1, the Bloch vector is derived from the actual quantum statevector computed by Qiskit. The visualization is a consequence of the simulation, not the simulation itself.

---

## 10. How to Start Locally

### Manual start

```powershell
# Backend
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python.exe run.py
# → http://localhost:8000

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

### Run tests

```powershell
# Backend (from backend/)
.venv\Scripts\python.exe -m pytest tests/ -v

# Frontend (from frontend/)
npm test
```

### Useful URLs

| URL | Description |
|-----|-------------|
| http://localhost:5173 | QubitLab UI |
| http://localhost:8000/health | Backend health check |
| http://localhost:8000/docs | Swagger interactive API docs |
| http://localhost:8000/redoc | ReDoc API documentation |

---

## 11. Known Issues and Notes

| Item | Note |
|------|------|
| Unicode in Windows console | State labels containing `⟩` characters display as `?` in Windows PowerShell due to `cp1252` encoding. This is a console display issue only — the values are correct in the browser and in test output. |
| `asyncio_mode` warning in pytest | `pytest-asyncio` not installed; the config option produces a harmless warning. Will be resolved when async agent tests are added in Phase 4. |
| `httpx2` deprecation warning | FastAPI's `TestClient` from `starlette` warns about `httpx`. This is a cosmetic deprecation from the library version on Python 3.14; tests pass correctly. |
| Three.js r128 → r168 | OrbitControls import path changed from CDN format to ES module: `three/examples/jsm/controls/OrbitControls.js`. Resolved in `BlochSphereRenderer.tsx`. |

---

## 12. Phase 1 → Phase 2 Handoff

Phase 2 (Multi-Qubit Circuit Editor) builds directly on the foundation established here:

- The `Circuit` Pydantic schema and SQLite tables are ready for multi-gate circuits
- The repository layer accepts new gate CRUD operations without modification to business logic
- The `BlochSphereRenderer` will be reused per-qubit with Bloch vectors derived from reduced density matrices (computed in Phase 3)
- The Zustand `simulationStore` will be extended with a `circuitStore` and `uiStore`
- The backend `engine.py` will be extended to support multi-qubit `QuantumCircuit` execution

No Phase 1 files need to be rewritten for Phase 2. All extensions are additive.
