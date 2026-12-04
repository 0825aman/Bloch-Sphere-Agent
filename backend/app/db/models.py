"""
SQLAlchemy ORM models.
All UUIDs stored as String (TEXT) for SQLite compatibility.
JSON columns use SQLAlchemy's JSON type, which works with both SQLite and PostgreSQL.
"""

from datetime import datetime
from sqlalchemy import Boolean, Column, String, Integer, Text, DateTime, JSON, ForeignKey, Index, func
from sqlalchemy.orm import relationship

from app.db.database import Base


# ── Execution run status values (stored as string) ───────────────────────────
# idle | running | completed | failed


class UserModel(Base):
    __tablename__ = "users"

    user_id           = Column(String, primary_key=True)
    email             = Column(String, nullable=False, unique=True, index=True)
    full_name         = Column(String, nullable=False)
    password_hash     = Column(String, nullable=True)
    auth_provider     = Column(String, nullable=False, default="email")  # email | google | both
    google_sub        = Column(String, nullable=True, unique=True, index=True)
    avatar_url        = Column(String, nullable=True)
    is_email_verified        = Column(Boolean, nullable=False, default=False)
    verified_at              = Column(DateTime, nullable=True)
    has_completed_onboarding = Column(Boolean, nullable=False, default=False)
    created_at               = Column(DateTime, default=func.now(), nullable=False)
    updated_at               = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    projects            = relationship("ProjectModel", back_populates="owner_user", cascade="all, delete-orphan")
    sessions            = relationship("UserSessionModel", back_populates="user", cascade="all, delete-orphan")
    verification_tokens = relationship("EmailVerificationTokenModel", back_populates="user", cascade="all, delete-orphan")


class EmailVerificationTokenModel(Base):
    __tablename__ = "email_verification_tokens"

    token_id    = Column(String, primary_key=True)
    user_id     = Column(String, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    email       = Column(String, nullable=False, index=True)
    code_hash   = Column(String, nullable=False)
    token_hash  = Column(String, nullable=False, unique=True)
    expires_at  = Column(DateTime, nullable=False)
    consumed_at = Column(DateTime, nullable=True)
    attempts    = Column(Integer, nullable=False, default=0)
    created_at  = Column(DateTime, default=func.now(), nullable=False)

    user = relationship("UserModel", back_populates="verification_tokens")


class ProjectModel(Base):
    __tablename__ = "projects"

    project_id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    owner_user_id = Column(String, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=True, index=True)
    owner_session_id = Column(String, nullable=True, index=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    owner_user = relationship("UserModel", back_populates="projects")
    circuits = relationship("CircuitModel", back_populates="project", cascade="all, delete-orphan")


class CircuitModel(Base):
    __tablename__ = "circuits"

    circuit_id = Column(String, primary_key=True)
    project_id = Column(String, ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    version = Column(Integer, nullable=False, default=1)
    circuit_json = Column(JSON, nullable=False)   # Full Circuit Pydantic dict
    owner_user_id = Column(String, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=True, index=True)
    owner_session_id = Column(String, nullable=True, index=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    project            = relationship("ProjectModel", back_populates="circuits")
    history            = relationship("CircuitHistoryModel", back_populates="circuit", cascade="all, delete-orphan")
    simulation_results = relationship("SimulationResultModel", back_populates="circuit", cascade="all, delete-orphan")
    execution_runs     = relationship("ExecutionRunModel", back_populates="circuit", cascade="all, delete-orphan")
    agent_executions   = relationship("AgentExecutionModel", back_populates="circuit", cascade="all, delete-orphan")
    activity_events    = relationship("AgentActivityEventModel", back_populates="circuit", cascade="all, delete-orphan")
    approval_requests  = relationship("AgentApprovalRequestModel", back_populates="circuit", cascade="all, delete-orphan")


class CircuitHistoryModel(Base):
    __tablename__ = "circuit_history"

    mutation_id = Column(String, primary_key=True)
    circuit_id = Column(String, ForeignKey("circuits.circuit_id", ondelete="CASCADE"), nullable=False)
    from_version = Column(Integer, nullable=False)
    to_version = Column(Integer, nullable=False)
    action = Column(String, nullable=False)
    actor = Column(String, nullable=False, default="user")   # "user" | "agent"
    summary = Column(String)
    before_json = Column(JSON, nullable=False)   # Full circuit snapshot before mutation
    after_json = Column(JSON, nullable=False)    # Full circuit snapshot after mutation
    created_at = Column(DateTime, default=func.now(), nullable=False)

    circuit = relationship("CircuitModel", back_populates="history")


class ExecutionRunModel(Base):
    """
    Tracks a single execution run of a circuit.
    One run corresponds to either a full simulation or a step-by-step simulation.
    Each run can have multiple SimulationResultModel rows (one per step).
    """
    __tablename__ = "execution_runs"

    run_id          = Column(String, primary_key=True)
    circuit_id      = Column(String, ForeignKey("circuits.circuit_id", ondelete="CASCADE"), nullable=False)
    circuit_version = Column(Integer, nullable=False)
    run_type        = Column(String, nullable=False, default="statevector")  # statevector|step|measurement
    status          = Column(String, nullable=False, default="idle")   # idle|running|completed|failed
    num_steps       = Column(Integer, nullable=True)                   # None until completed
    result_json     = Column(JSON, nullable=True)                      # Persisted measurement/run payload
    started_at      = Column(DateTime, default=func.now(), nullable=False)
    completed_at    = Column(DateTime, nullable=True)

    circuit         = relationship("CircuitModel", back_populates="execution_runs")
    results         = relationship("SimulationResultModel", back_populates="run", cascade="all, delete-orphan")


class SimulationResultModel(Base):
    __tablename__ = "simulation_results"

    simulation_id   = Column(String, primary_key=True)
    circuit_id      = Column(String, ForeignKey("circuits.circuit_id", ondelete="CASCADE"), nullable=False)
    circuit_version = Column(Integer, nullable=False)
    # Phase 3: optional step index and run reference
    step_index      = Column(Integer, nullable=True)      # None = full-circuit result; 0..N-1 = step snapshot
    run_id          = Column(String, ForeignKey("execution_runs.run_id", ondelete="CASCADE"), nullable=True)
    result_json     = Column(JSON, nullable=False)
    simulated_at    = Column(DateTime, default=func.now(), nullable=False)

    circuit         = relationship("CircuitModel", back_populates="simulation_results")
    run             = relationship("ExecutionRunModel", back_populates="results")


class ConversationMessageModel(Base):
    """
    Phase 4 Layer A memory: persists user, assistant, and tool call records
    scoped by thread_id (`circuit_{circuit_id}`).
    """
    __tablename__ = "conversation_messages"

    id          = Column(String, primary_key=True)
    project_id  = Column(String, nullable=False)
    circuit_id  = Column(String, nullable=False, index=True)
    thread_id   = Column(String, nullable=False, index=True)
    role        = Column(String, nullable=False)        # 'user' | 'assistant' | 'tool'
    content     = Column(Text, nullable=True)
    tool_name   = Column(String, nullable=True)
    tool_input  = Column(Text, nullable=True)           # JSON string
    tool_output = Column(Text, nullable=True)           # JSON string
    is_summary  = Column(Boolean, nullable=False, default=False)
    created_at  = Column(DateTime, default=func.now(), nullable=False)

    __table_args__ = (
        Index("idx_conv_thread", "thread_id", "created_at"),
        Index("idx_conv_circuit", "circuit_id", "created_at"),
    )


class AgentRateLimitModel(Base):
    """
    Phase 4 rate-limit and usage ledger.
    Tracks per-session hourly limits, global daily limits, token usage, and latency.
    """
    __tablename__ = "agent_rate_limits"

    id            = Column(String, primary_key=True)
    session_id    = Column(String, nullable=False, index=True)
    circuit_id    = Column(String, nullable=True)
    provider      = Column(String, nullable=False)
    model         = Column(String, nullable=False)
    tokens_used   = Column(Integer, nullable=False, default=0)
    latency_ms    = Column(Integer, nullable=False, default=0)
    status        = Column(String, nullable=False, default="success")  # success | error
    error_message = Column(Text, nullable=True)
    created_at    = Column(DateTime, default=func.now(), nullable=False, index=True)

    __table_args__ = (
        Index("idx_rate_limit_session_time", "session_id", "created_at"),
    )


class AgentExecutionModel(Base):
    """
    Phase 5 source explorer & traceability record for one user turn through the
    LangGraph agent runtime. Never stores raw prompts, secrets, or hidden CoT.
    """
    __tablename__ = "agent_executions"

    execution_id            = Column(String, primary_key=True)
    circuit_id              = Column(String, ForeignKey("circuits.circuit_id", ondelete="CASCADE"), nullable=False, index=True)
    project_id              = Column(String, nullable=False)
    session_id              = Column(String, nullable=False, index=True)
    thread_id               = Column(String, nullable=False, index=True)
    status                  = Column(String, nullable=False, default="running")  # running|awaiting_approval|completed|failed
    user_message            = Column(Text, nullable=False)
    assistant_message       = Column(Text, nullable=True)
    reasoning_summary       = Column(Text, nullable=True)
    provider                = Column(String, nullable=True)
    model                   = Column(String, nullable=True)
    tokens_used             = Column(Integer, nullable=False, default=0)
    latency_ms              = Column(Integer, nullable=False, default=0)
    circuit_version_start   = Column(Integer, nullable=False)
    circuit_version_end     = Column(Integer, nullable=True)
    simulation_id           = Column(String, nullable=True)
    checkpoint_ref          = Column(String, nullable=True)
    nodes_visited_json      = Column(JSON, nullable=False, default=list)
    tool_calls_json         = Column(JSON, nullable=False, default=list)
    validation_summary_json = Column(JSON, nullable=True)
    error_message           = Column(Text, nullable=True)
    created_at              = Column(DateTime, default=func.now(), nullable=False, index=True)
    completed_at            = Column(DateTime, nullable=True)

    circuit         = relationship("CircuitModel", back_populates="agent_executions")
    activity_events = relationship("AgentActivityEventModel", back_populates="execution", cascade="all, delete-orphan")
    approvals       = relationship("AgentApprovalRequestModel", back_populates="execution", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_agent_exec_circuit_time", "circuit_id", "created_at"),
        Index("idx_agent_exec_session_time", "session_id", "created_at"),
    )


class AgentActivityEventModel(Base):
    """
    Phase 5 chronological timeline event emitted during an agent execution.
    """
    __tablename__ = "agent_activity_events"

    event_id        = Column(String, primary_key=True)
    execution_id    = Column(String, ForeignKey("agent_executions.execution_id", ondelete="CASCADE"), nullable=False, index=True)
    circuit_id      = Column(String, ForeignKey("circuits.circuit_id", ondelete="CASCADE"), nullable=False, index=True)
    session_id      = Column(String, nullable=False, index=True)
    event_type      = Column(String, nullable=False)
    title           = Column(String, nullable=False)
    status          = Column(String, nullable=False, default="completed")
    description     = Column(Text, nullable=False)
    tool_name       = Column(String, nullable=True)
    duration_ms     = Column(Integer, nullable=True)
    circuit_version = Column(Integer, nullable=True)
    operation_id    = Column(String, nullable=True)
    details_json    = Column(JSON, nullable=True)
    created_at      = Column(DateTime, default=func.now(), nullable=False, index=True)

    execution = relationship("AgentExecutionModel", back_populates="activity_events")
    circuit   = relationship("CircuitModel", back_populates="activity_events")

    __table_args__ = (
        Index("idx_agent_activity_circuit_time", "circuit_id", "created_at"),
        Index("idx_agent_activity_exec_time", "execution_id", "created_at"),
    )


class AgentApprovalRequestModel(Base):
    """
    Phase 5 human-in-the-loop approval record staging validated agent circuit mutations.
    """
    __tablename__ = "agent_approval_requests"

    approval_id           = Column(String, primary_key=True)
    execution_id          = Column(String, ForeignKey("agent_executions.execution_id", ondelete="CASCADE"), nullable=False, index=True)
    circuit_id            = Column(String, ForeignKey("circuits.circuit_id", ondelete="CASCADE"), nullable=False, index=True)
    project_id            = Column(String, nullable=False)
    session_id            = Column(String, nullable=False, index=True)
    operation_type        = Column(String, nullable=False)
    summary               = Column(Text, nullable=False)
    base_version          = Column(Integer, nullable=False)
    status                = Column(String, nullable=False, default="pending")  # pending|approved|rejected|invalidated|failed
    operations_json       = Column(JSON, nullable=False)
    proposed_circuit_json = Column(JSON, nullable=False)
    diff_json             = Column(JSON, nullable=False)
    validation_json       = Column(JSON, nullable=False)
    consequences_json     = Column(JSON, nullable=False)
    decision_reason       = Column(Text, nullable=True)
    decided_by_session_id = Column(String, nullable=True)
    applied_version       = Column(Integer, nullable=True)
    simulation_id         = Column(String, nullable=True)
    created_at            = Column(DateTime, default=func.now(), nullable=False, index=True)
    decided_at            = Column(DateTime, nullable=True)

    execution = relationship("AgentExecutionModel", back_populates="approvals")
    circuit   = relationship("CircuitModel", back_populates="approval_requests")

    __table_args__ = (
        Index("idx_agent_approval_circuit_status", "circuit_id", "status", "created_at"),
    )


class UserSessionModel(Base):
    """
    Phase 6+ server-side session lifecycle ledger supporting expiration, revocation,
    authenticated user identity, and per-session LLM provider/model preferences.
    """
    __tablename__ = "user_sessions"

    session_id   = Column(String, primary_key=True)
    user_id      = Column(String, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=True, index=True)
    created_at   = Column(DateTime, default=func.now(), nullable=False)
    expires_at   = Column(DateTime, nullable=False)
    last_seen_at = Column(DateTime, default=func.now(), nullable=False)
    revoked_at   = Column(DateTime, nullable=True)
    user_agent   = Column(String, nullable=True)
    llm_provider = Column(String, nullable=True)
    llm_model    = Column(String, nullable=True)

    user = relationship("UserModel", back_populates="sessions")
