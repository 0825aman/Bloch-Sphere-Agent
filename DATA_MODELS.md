# QubitLab — Data Models

> **Status:** Implemented (Phases 1–6 Complete — Alembic `0001` through `0005_phase6_production`)  
> **Version:** 3.0 (Phase 6 Schema Sync)  
> **Date:** 2026-12-02

---

## Overview

All data models are defined canonically in Python using Pydantic v2 for API contracts. Database persistence uses SQLAlchemy ORM models backed by SQLite (Phases 1–5) with a repository layer that is designed for PostgreSQL migration in Phase 6.

TypeScript equivalents are derived from the same schemas and placed in `frontend/src/types/`.

---

## Database Strategy

### SQLite (Phase 1–5)

SQLite is embedded in Python's standard library. No separate installation or database server is required. The database is a single file at `backend/data/qubitlab.db`, created automatically on first run.

**SQLite configuration:**
- WAL (Write-Ahead Logging) mode enabled for concurrent reads
- `check_same_thread=False` with SQLAlchemy connection pool management
- Alembic manages schema migrations from day one, ensuring upgrade paths

### PostgreSQL Migration Path (Phase 6)

The repository layer (`repositories.py`) abstracts all database operations. Migrating to PostgreSQL requires:
1. Update `DATABASE_URL` in `.env` to a PostgreSQL connection string
2. Run `alembic upgrade head` to apply all existing migrations to the new database
3. No business logic changes required

**Migration seam:** `repositories.py` is the only file that constructs SQL queries. All other backend code calls repository methods, not raw SQL.

---

## Pydantic Models (API Contracts)

### Circuit Models

#### `Qubit`

```python
class Qubit(BaseModel):
    id: str                    # "q0", "q1", ...
    index: int                 # 0-based index
    label: str                 # Human-readable label, e.g. "q[0]"
    initial_state: str         # "|0>" | "|1>" | "|+>" | "|->"
```

---

#### `GateParameter`

```python
class GateParameter(BaseModel):
    theta: Optional[float] = None   # Rx, Ry, Rz rotation angle in radians
    phi: Optional[float] = None     # For U gate
    lam: Optional[float] = None     # For U gate
```

---

#### `GateType` and `Gate`

```python
class GateType(str, Enum):
    H = "H"
    X = "X"
    Y = "Y"
    Z = "Z"
    S = "S"
    SDG = "Sdg"
    T = "T"
    TDG = "Tdg"
    SX = "SX"
    SXDG = "SXdg"
    RX = "RX"
    RY = "RY"
    RZ = "RZ"
    CNOT = "CNOT"
    CZ = "CZ"
    SWAP = "SWAP"
    CCX = "CCX"
    MEASURE = "Measure"

class ValidationStatus(str, Enum):
    VALID = "valid"
    WARNING = "warning"
    ERROR = "error"

class Gate(BaseModel):
    id: str
    type: GateType
    targets: List[str]            # Qubit IDs
    controls: List[str]           # Qubit IDs (empty for single-qubit gates)
    parameters: GateParameter
    step: int                     # Column position in the circuit
    position: Dict[str, int]      # {"column": 0, "row": 0}
    validation_status: ValidationStatus = ValidationStatus.VALID
    validation_message: str = ""
```

---

#### `Measurement`

```python
class Measurement(BaseModel):
    id: str
    qubit_id: str
    classical_bit: int
    step: int
```

---

#### `Circuit`

```python
class Circuit(BaseModel):
    circuit_id: str
    project_id: str
    name: str
    version: int
    created_at: datetime
    updated_at: datetime
    num_qubits: int
    qubits: List[Qubit]
    gates: List[Gate]
    measurements: List[Measurement]
    metadata: Dict[str, Any] = {}
```

---

#### `CircuitMutation`

Represents a single change to the circuit. Stored in the SQLite `circuit_history` table.

```python
class MutationAction(str, Enum):
    ADD_GATE = "add_gate"
    REMOVE_GATE = "remove_gate"
    REPLACE_GATE = "replace_gate"
    UPDATE_GATE_PARAMS = "update_gate_parameters"
    MOVE_GATE = "move_gate"
    ADD_QUBIT = "add_qubit"
    REMOVE_QUBIT = "remove_qubit"
    ADD_MEASUREMENT = "add_measurement"
    REMOVE_MEASUREMENT = "remove_measurement"

class CircuitMutation(BaseModel):
    mutation_id: str
    circuit_id: str
    from_version: int
    to_version: int
    action: MutationAction
    actor: str                     # "user" | "agent"
    summary: str                   # Human-readable description
    before_snapshot: Circuit       # Full circuit before mutation
    after_snapshot: Circuit        # Full circuit after mutation
    timestamp: datetime
```

---

### Simulation Models

#### `BlochVector`

```python
class BlochVector(BaseModel):
    x: float    # [-1, 1]
    y: float    # [-1, 1]
    z: float    # [-1, 1]
```

---

#### `ReducedQubitState`

```python
class ReducedQubitState(BaseModel):
    qubit_id: str
    bloch_vector: BlochVector
    is_mixed: bool
    purity: float                  # Tr(rho^2), range [0.5, 1.0] for a qubit
    theta_deg: float               # Polar angle 0-180 degrees
    phi_deg: float                 # Azimuthal angle -180 to 180 degrees
    state_label: str               # Named state or "Superposition"
```

---

#### `BasisStateAmplitude`

```python
class BasisStateAmplitude(BaseModel):
    basis: str                     # e.g. "00", "01", "10", "11"
    amplitude_re: float
    amplitude_im: float
    probability: float             # |amplitude|^2
```

---

#### `EntanglementInfo`

```python
class EntanglementInfo(BaseModel):
    is_entangled: bool
    entangled_pairs: List[List[str]]    # e.g. [["q0", "q1"]]
```

---

#### `SimulationResult`

```python
class SimulationResult(BaseModel):
    simulation_id: str
    circuit_id: str
    circuit_version: int
    num_qubits: int
    statevector: List[BasisStateAmplitude]
    per_qubit: List[ReducedQubitState]
    entanglement_info: EntanglementInfo
    execution_step: Optional[int] = None
    is_stale: bool = False
    simulated_at: datetime
```

---

### Agent Models

#### `AgentMessage`

```python
class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"

class ToolCallRecord(BaseModel):
    tool: str
    args: Dict[str, Any]
    result_summary: str
    status: str    # "success" | "error"

class AgentMessage(BaseModel):
    message_id: str
    session_id: str
    role: MessageRole
    content: str
    tool_calls: List[ToolCallRecord] = []
    circuit_modified: bool = False
    new_circuit_version: Optional[int] = None
    timestamp: datetime
```

---

#### `AgentContext`

```python
class CircuitSummary(BaseModel):
    num_qubits: int
    num_gates: int
    gate_sequence: List[str]           # ["H on q[0]", "CNOT q[0] to q[1]"]
    has_measurements: bool

class SimulationSummary(BaseModel):
    is_stale: bool
    last_simulated_version: Optional[int]
    top_states: List[BasisStateAmplitude]  # Top 5 by probability

class AgentContext(BaseModel):
    session_id: str
    circuit_id: str
    circuit_version: int
    llm_provider: str
    llm_model: str
    circuit_summary: CircuitSummary
    simulation_summary: SimulationSummary
    selected_qubit: Optional[str]
    selected_gate: Optional[str]
    validation_errors: List[str]
    validation_warnings: List[str]
    recent_changes: List[Dict[str, Any]]   # Last 5 mutations
    conversation_history: List[AgentMessage]
```

---

#### `ConfirmationRequest`

```python
class ConfirmationRequest(BaseModel):
    confirmation_token: str
    action: str
    details: str
    pending_tool: str
    pending_args: Dict[str, Any]
    expires_at: datetime
```

---

### Settings Models

```python
class LLMProviderName(str, Enum):
    OLLAMA = "ollama"
    OPENAI = "openai"
    GROQ = "groq"
    GEMINI = "gemini"
    WATSONX = "watsonx"

class LLMConfig(BaseModel):
    provider: LLMProviderName = LLMProviderName.OLLAMA
    model: str = "llama3.2"
    ollama_base_url: str = "http://localhost:11434"
    openai_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    watsonx_api_key: Optional[str] = None

class AppSettings(BaseModel):
    llm: LLMConfig
    auto_simulate_threshold: int = 5    # Qubits; configurable 1-20
    simulation_debounce_ms: int = 500
```

---

### Validation Models

```python
class ValidationSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"

class ValidationIssue(BaseModel):
    code: str                           # e.g. "INVALID_QUBIT_REFERENCE"
    severity: ValidationSeverity
    gate_ids: List[str] = []
    qubit_ids: List[str] = []
    message: str
    suggestion: Optional[str] = None

class ValidationResult(BaseModel):
    is_valid: bool
    circuit_version: int
    errors: List[ValidationIssue]
    warnings: List[ValidationIssue]
```

---

## Validation Error Codes

| Code | Severity | Description |
|------|----------|-------------|
| `INVALID_QUBIT_REFERENCE` | error | Gate references a qubit that does not exist |
| `CONTROL_EQUALS_TARGET` | error | Control and target qubit are the same |
| `MISSING_PARAMETER` | error | Required gate parameter (e.g. theta) is missing |
| `PARAMETER_OUT_OF_RANGE` | error | Rotation angle outside valid range |
| `UNSUPPORTED_GATE_TYPE` | error | Unknown gate type |
| `STEP_CONFLICT` | error | Two gates on the same qubit at the same step |
| `MEASUREMENT_NOT_LAST` | warning | Measurement gate is not the last operation on a qubit |
| `ADJACENT_INVERSE_GATES` | warning | Adjacent gates that cancel each other (e.g. X then X) |
| `REPEATED_Z_ON_SAME_QUBIT` | warning | Multiple Z-axis phase gates without intermediate operations |
| `CIRCUIT_EMPTY` | warning | Circuit has no gates |
| `QUBIT_IDLE` | warning | A qubit has no gates applied to it |

---

## SQLAlchemy ORM Models (SQLite)

These are the database table definitions used from Phase 1. All UUIDs are stored as strings (TEXT) in SQLite for compatibility.

### `projects` Table

```python
class ProjectModel(Base):
    __tablename__ = "projects"
    project_id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    circuits = relationship("CircuitModel", back_populates="project")
```

### `circuits` Table

```python
class CircuitModel(Base):
    __tablename__ = "circuits"
    circuit_id = Column(String, primary_key=True)
    project_id = Column(String, ForeignKey("projects.project_id"), nullable=False)
    name = Column(String, nullable=False)
    version = Column(Integer, nullable=False, default=1)
    circuit_json = Column(JSON, nullable=False)   # Full circuit JSON
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    project = relationship("ProjectModel", back_populates="circuits")
```

### `circuit_history` Table

```python
class CircuitHistoryModel(Base):
    __tablename__ = "circuit_history"
    mutation_id = Column(String, primary_key=True)
    circuit_id = Column(String, ForeignKey("circuits.circuit_id"), nullable=False)
    from_version = Column(Integer, nullable=False)
    to_version = Column(Integer, nullable=False)
    action = Column(String, nullable=False)
    actor = Column(String, nullable=False)      # "user" | "agent"
    summary = Column(String)
    before_json = Column(JSON, nullable=False)   # Full circuit before mutation
    after_json = Column(JSON, nullable=False)    # Full circuit after mutation
    created_at = Column(DateTime, default=func.now())
```

### `simulation_results` Table

```python
class SimulationResultModel(Base):
    __tablename__ = "simulation_results"
    simulation_id = Column(String, primary_key=True)
    circuit_id = Column(String, ForeignKey("circuits.circuit_id"), nullable=False)
    circuit_version = Column(Integer, nullable=False)
    result_json = Column(JSON, nullable=False)
    simulated_at = Column(DateTime, default=func.now())
```

### `agent_sessions` Table

```python
class AgentSessionModel(Base):
    __tablename__ = "agent_sessions"
    session_id = Column(String, primary_key=True)
    circuit_id = Column(String, ForeignKey("circuits.circuit_id"))
    history_json = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
```

---

## Repository Layer Interface

The repository layer provides DB-agnostic data access. All business logic calls these methods, never raw SQL.

```python
class CircuitRepository:
    def create(self, circuit: Circuit) -> Circuit: ...
    def get_by_id(self, circuit_id: str) -> Optional[Circuit]: ...
    def update(self, circuit: Circuit) -> Circuit: ...
    def delete(self, circuit_id: str) -> None: ...
    def get_history(self, circuit_id: str) -> List[CircuitMutation]: ...
    def save_mutation(self, mutation: CircuitMutation) -> None: ...
    def get_version_snapshot(self, circuit_id: str, version: int) -> Optional[Circuit]: ...

class SimulationRepository:
    def save_result(self, result: SimulationResult) -> None: ...
    def get_latest(self, circuit_id: str) -> Optional[SimulationResult]: ...
    def get_by_version(self, circuit_id: str, version: int) -> Optional[SimulationResult]: ...

class AgentSessionRepository:
    def get_or_create(self, session_id: str, circuit_id: str) -> AgentSession: ...
    def append_message(self, session_id: str, message: AgentMessage) -> None: ...
    def get_history(self, session_id: str) -> List[AgentMessage]: ...

class ProjectRepository:
    def create(self, name: str) -> Project: ...
    def list_all(self) -> List[Project]: ...
    def list_circuits(self, project_id: str) -> List[Circuit]: ...
```

This interface is identical whether the backing store is SQLite or PostgreSQL. Switching databases requires only changing the SQLAlchemy engine URL.

---

## Circuit JSON Stored in Database

Circuit JSON stored in the `circuits` and `circuit_history` tables follows the full `Circuit` Pydantic schema. The `circuit_json` column stores the complete serialized circuit including all qubits, gates, measurements, and metadata. This allows instant full restoration from any historical version without joining multiple tables.

**Trade-off:** Storing full snapshots in `circuit_history` uses more storage than diff-based approaches but enables instant rollback and simplified undo/redo logic. For typical circuits (< 50 gates), snapshot size is negligible (< 10 KB per snapshot).

---

## Phase 4–5 Implemented Schema Extensions (`0003_phase4_agent` & `0004_phase5_agentic`)

Implemented SQLAlchemy ORM models in `backend/app/db/models.py`:

- **`projects` & `circuits`:** Added nullable `owner_session_id` (indexed) for backwards-compatible session ownership enforcement.
- **`execution_runs`:** Added `run_type` (`"statevector" | "step" | "measurement"`) and `result_json` (persisted sampled measurement payloads).
- **`conversation_messages` & `agent_rate_limits`:** Phase 4 persistent Layer A memory and per-session quota/rate-limit telemetry ledger.
- **`agent_executions`:** Tracks per-turn execution metadata (`execution_id`, `circuit_id`, `session_id`, `thread_id`, `checkpoint_ref`, `status`, sanitized `reasoning_summary`, `nodes_visited_json`, `tool_calls_json`, `validation_summary_json`, `circuit_version_start`, `circuit_version_end`, `simulation_id`, `latency_ms`, `tokens_used`, redacted `error_message`).
- **`agent_activity_events`:** Chronological event stream per execution/circuit (`event_id`, `event_type`, `title`, `status`, `description`, `tool_name`, `duration_ms`, `circuit_version`, `operation_id`, `details_json`).
- **`agent_approval_requests`:** Staged human-in-the-loop circuit modification requests (`approval_id`, `execution_id`, `circuit_id`, `session_id`, `operation_type`, `summary`, `base_version`, `status` [`pending | executing | approved | rejected | invalidated | failed`], `operations_json`, `proposed_circuit_json`, `diff_json`, `validation_json`, `consequences_json`, `decision_reason`, `applied_version`, `simulation_id`).

Pydantic semantic diff & export models also extend simulation results in `backend/app/core/simulation/results.py` with `ComplexEntry`, optional full `density_matrix` (`<= 3` qubits), per-qubit 2×2 `density_matrix`, `execution_time_ms`, `simulator_backend`, and `provenance` (`"exact_statevector" | "sampled_measurement"`).

---

## Phase 6 Schema Extensions (`0005_phase6_production`)

- **Linear Alembic Migration Graph:** Fixed `0002_phase3_simulation` (`down_revision = '0001'`) and updated `env.py` so `alembic upgrade head` applies linearly across `<base> -> 0001 -> 0002_phase3_simulation -> 0003_phase4_agent -> 0004_phase5_agentic -> 0005_phase6_production` on SQLite or PostgreSQL `DATABASE_URL`.
- **`user_sessions` Table (`UserSessionModel`):** Tracks session lifecycle for REST and WebSocket validation (`session_id` PK, `created_at`, `expires_at`, `last_seen_at`, `revoked_at`, `user_agent`).
- **Composite Query Indexes:**
  - `idx_history_circuit_version` on `circuit_history(circuit_id, to_version)`
  - `idx_sim_circuit_ver_time` on `simulation_results(circuit_id, circuit_version, simulated_at)`
  - `idx_exec_runs_circuit_time` on `execution_runs(circuit_id, run_type, started_at)`
- **SQLite Engine Pragmas (`database.py`):** Sets `WAL` journaling, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, and `PRAGMA synchronous=NORMAL`, plus online consistent snapshots via `app/db/backup.py`.
