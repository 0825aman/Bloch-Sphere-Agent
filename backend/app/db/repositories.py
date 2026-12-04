"""
Repository layer — DB-agnostic data access interface.

All business logic calls these methods, never raw SQL.
This is the migration seam: switching to PostgreSQL requires
only changing DATABASE_URL — no repository changes needed.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.db.models import (
    AgentActivityEventModel,
    AgentApprovalRequestModel,
    AgentExecutionModel,
    AgentRateLimitModel,
    CircuitHistoryModel,
    CircuitModel,
    ConversationMessageModel,
    ExecutionRunModel,
    ProjectModel,
    SimulationResultModel,
    UserSessionModel,
)


def _utcnow() -> datetime:
    """Return current UTC time as naive datetime (compatible with SQLite)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ── Project repository ────────────────────────────────────────────────────────

def create_project(
    db: Session,
    name: str,
    owner_session_id: Optional[str] = None,
) -> ProjectModel:
    project = ProjectModel(
        project_id=str(uuid.uuid4()),
        name=name,
        owner_session_id=owner_session_id,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def get_project(db: Session, project_id: str) -> Optional[ProjectModel]:
    return db.query(ProjectModel).filter(ProjectModel.project_id == project_id).first()


def list_projects(
    db: Session,
    owner_session_id: Optional[str] = None,
) -> list[ProjectModel]:
    query = db.query(ProjectModel)
    if owner_session_id is not None:
        query = query.filter(
            (ProjectModel.owner_session_id.is_(None))
            | (ProjectModel.owner_session_id == owner_session_id)
        )
    else:
        query = query.filter(ProjectModel.owner_session_id.is_(None))
    return query.order_by(ProjectModel.updated_at.desc()).all()


# ── Circuit repository ────────────────────────────────────────────────────────

def create_circuit(
    db: Session,
    project_id: str,
    name: str,
    circuit_json: dict,
    owner_session_id: Optional[str] = None,
) -> CircuitModel:
    circuit = CircuitModel(
        circuit_id=str(uuid.uuid4()),
        project_id=project_id,
        name=name,
        version=1,
        circuit_json=circuit_json,
        owner_session_id=owner_session_id,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(circuit)
    db.commit()
    db.refresh(circuit)
    return circuit


def get_circuit(db: Session, circuit_id: str) -> Optional[CircuitModel]:
    return db.query(CircuitModel).filter(CircuitModel.circuit_id == circuit_id).first()


def update_circuit(db: Session, circuit_id: str, circuit_json: dict, new_version: int) -> Optional[CircuitModel]:
    circuit = get_circuit(db, circuit_id)
    if circuit is None:
        return None
    circuit.circuit_json = circuit_json
    flag_modified(circuit, "circuit_json")
    circuit.version = new_version
    circuit.updated_at = _utcnow()
    db.commit()
    db.refresh(circuit)
    return circuit


def delete_circuit(db: Session, circuit_id: str) -> bool:
    circuit = get_circuit(db, circuit_id)
    if circuit is None:
        return False
    db.delete(circuit)
    db.commit()
    return True


def list_circuits_for_project(
    db: Session,
    project_id: str,
    owner_session_id: Optional[str] = None,
) -> list[CircuitModel]:
    query = db.query(CircuitModel).filter(CircuitModel.project_id == project_id)
    if owner_session_id is not None:
        query = query.filter(
            (CircuitModel.owner_session_id.is_(None))
            | (CircuitModel.owner_session_id == owner_session_id)
        )
    else:
        query = query.filter(CircuitModel.owner_session_id.is_(None))
    return query.order_by(CircuitModel.updated_at.desc()).all()


# ── Circuit history (undo/redo) ───────────────────────────────────────────────

def save_mutation(
    db: Session,
    circuit_id: str,
    from_version: int,
    to_version: int,
    action: str,
    actor: str,
    summary: str,
    before_json: dict,
    after_json: dict,
) -> CircuitHistoryModel:
    mutation = CircuitHistoryModel(
        mutation_id=str(uuid.uuid4()),
        circuit_id=circuit_id,
        from_version=from_version,
        to_version=to_version,
        action=action,
        actor=actor,
        summary=summary,
        before_json=before_json,
        after_json=after_json,
        created_at=_utcnow(),
    )
    db.add(mutation)
    db.commit()
    db.refresh(mutation)
    return mutation


def get_circuit_history(db: Session, circuit_id: str) -> list[CircuitHistoryModel]:
    return (
        db.query(CircuitHistoryModel)
        .filter(CircuitHistoryModel.circuit_id == circuit_id)
        .order_by(CircuitHistoryModel.created_at.desc())
        .all()
    )


def get_circuit_history_paginated(
    db: Session,
    circuit_id: str,
    *,
    limit: int = 25,
    offset: int = 0,
) -> tuple[list[CircuitHistoryModel], int]:
    """Return paginated circuit history ordered newest-first alongside total count."""
    base = db.query(CircuitHistoryModel).filter(CircuitHistoryModel.circuit_id == circuit_id)
    total = int(base.count())
    items = (
        base.order_by(CircuitHistoryModel.to_version.desc(), CircuitHistoryModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return items, total


def get_circuit_snapshot_by_version(
    db: Session,
    circuit_id: str,
    version: int,
) -> Optional[dict]:
    """Resolve the canonical circuit JSON dict for a historical or current version."""
    circuit = get_circuit(db, circuit_id)
    if circuit is not None and circuit.version == version:
        return dict(circuit.circuit_json)
    after_row = (
        db.query(CircuitHistoryModel)
        .filter(
            CircuitHistoryModel.circuit_id == circuit_id,
            CircuitHistoryModel.to_version == version,
        )
        .order_by(CircuitHistoryModel.created_at.desc())
        .first()
    )
    if after_row is not None:
        return dict(after_row.after_json)
    before_row = (
        db.query(CircuitHistoryModel)
        .filter(
            CircuitHistoryModel.circuit_id == circuit_id,
            CircuitHistoryModel.from_version == version,
        )
        .order_by(CircuitHistoryModel.created_at.asc())
        .first()
    )
    if before_row is not None:
        return dict(before_row.before_json)
    return None


def get_previous_snapshot(db: Session, circuit_id: str, current_version: int) -> Optional[dict]:
    """Return the before_json of the most recent mutation at current_version."""
    record = (
        db.query(CircuitHistoryModel)
        .filter(
            CircuitHistoryModel.circuit_id == circuit_id,
            CircuitHistoryModel.to_version == current_version,
        )
        .order_by(CircuitHistoryModel.created_at.desc())
        .first()
    )
    return record.before_json if record else None


# ── Simulation result repository ──────────────────────────────────────────────

def save_simulation_result(
    db: Session,
    circuit_id: str,
    circuit_version: int,
    result_json: dict,
) -> SimulationResultModel:
    result = SimulationResultModel(
        simulation_id=str(uuid.uuid4()),
        circuit_id=circuit_id,
        circuit_version=circuit_version,
        result_json=result_json,
        simulated_at=_utcnow(),
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def get_latest_simulation(db: Session, circuit_id: str) -> Optional[SimulationResultModel]:
    """Return the most recent full-circuit simulation result (step_index IS NULL)."""
    return (
        db.query(SimulationResultModel)
        .filter(
            SimulationResultModel.circuit_id == circuit_id,
            SimulationResultModel.step_index.is_(None),
        )
        .order_by(SimulationResultModel.simulated_at.desc())
        .first()
    )


def save_step_result(
    db: Session,
    run_id: str,
    circuit_id: str,
    circuit_version: int,
    step_index: int,
    result_json: dict,
) -> SimulationResultModel:
    """Persist a single step snapshot within an execution run."""
    result = SimulationResultModel(
        simulation_id=str(uuid.uuid4()),
        circuit_id=circuit_id,
        circuit_version=circuit_version,
        step_index=step_index,
        run_id=run_id,
        result_json=result_json,
        simulated_at=_utcnow(),
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def get_step_result(db: Session, run_id: str, step_index: int) -> Optional[SimulationResultModel]:
    return (
        db.query(SimulationResultModel)
        .filter(
            SimulationResultModel.run_id == run_id,
            SimulationResultModel.step_index == step_index,
        )
        .first()
    )


def get_all_step_results(db: Session, run_id: str) -> list[SimulationResultModel]:
    return (
        db.query(SimulationResultModel)
        .filter(SimulationResultModel.run_id == run_id)
        .order_by(SimulationResultModel.step_index)
        .all()
    )


# ── Execution run repository ──────────────────────────────────────────────────

def create_execution_run(
    db: Session,
    circuit_id: str,
    circuit_version: int,
    run_type: str = "statevector",
    result_json: Optional[dict] = None,
) -> ExecutionRunModel:
    run = ExecutionRunModel(
        run_id=str(uuid.uuid4()),
        circuit_id=circuit_id,
        circuit_version=circuit_version,
        run_type=run_type,
        status="running",
        result_json=result_json,
        started_at=_utcnow(),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def update_execution_run(
    db: Session,
    run_id: str,
    status: str,
    num_steps: Optional[int] = None,
    result_json: Optional[dict] = None,
) -> Optional[ExecutionRunModel]:
    run = db.query(ExecutionRunModel).filter(ExecutionRunModel.run_id == run_id).first()
    if run is None:
        return None
    run.status = status
    if num_steps is not None:
        run.num_steps = num_steps
    if result_json is not None:
        run.result_json = result_json
        flag_modified(run, "result_json")
    if status in ("completed", "failed"):
        run.completed_at = _utcnow()
    db.commit()
    db.refresh(run)
    return run


def get_latest_execution_run_by_type(
    db: Session,
    circuit_id: str,
    run_type: str,
) -> Optional[ExecutionRunModel]:
    return (
        db.query(ExecutionRunModel)
        .filter(
            ExecutionRunModel.circuit_id == circuit_id,
            ExecutionRunModel.run_type == run_type,
        )
        .order_by(ExecutionRunModel.started_at.desc())
        .first()
    )


def get_execution_run(db: Session, run_id: str) -> Optional[ExecutionRunModel]:
    return db.query(ExecutionRunModel).filter(ExecutionRunModel.run_id == run_id).first()


def get_latest_execution_run(db: Session, circuit_id: str) -> Optional[ExecutionRunModel]:
    return (
        db.query(ExecutionRunModel)
        .filter(ExecutionRunModel.circuit_id == circuit_id)
        .order_by(ExecutionRunModel.started_at.desc())
        .first()
    )


def list_execution_runs(db: Session, circuit_id: str) -> list[ExecutionRunModel]:
    return (
        db.query(ExecutionRunModel)
        .filter(ExecutionRunModel.circuit_id == circuit_id)
        .order_by(ExecutionRunModel.started_at.desc())
        .all()
    )


# ── Phase 4: Conversation memory repository ───────────────────────────────────

def save_conversation_message(
    db: Session,
    *,
    project_id: str,
    circuit_id: str,
    thread_id: str,
    role: str,
    content: Optional[str] = None,
    tool_name: Optional[str] = None,
    tool_input: Optional[str] = None,
    tool_output: Optional[str] = None,
    is_summary: bool = False,
) -> ConversationMessageModel:
    msg = ConversationMessageModel(
        id=str(uuid.uuid4()),
        project_id=project_id,
        circuit_id=circuit_id,
        thread_id=thread_id,
        role=role,
        content=content,
        tool_name=tool_name,
        tool_input=tool_input,
        tool_output=tool_output,
        is_summary=is_summary,
        created_at=_utcnow(),
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def get_conversation_messages(
    db: Session,
    thread_id: str,
    limit: int = 20,
) -> list[ConversationMessageModel]:
    """Return the most recent `limit` messages for a thread in chronological order."""
    rows = (
        db.query(ConversationMessageModel)
        .filter(ConversationMessageModel.thread_id == thread_id)
        .order_by(ConversationMessageModel.created_at.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return rows


def get_conversation_messages_by_circuit(
    db: Session,
    circuit_id: str,
    limit: int = 20,
) -> list[ConversationMessageModel]:
    """Return the most recent `limit` messages for a circuit in chronological order."""
    rows = (
        db.query(ConversationMessageModel)
        .filter(ConversationMessageModel.circuit_id == circuit_id)
        .order_by(ConversationMessageModel.created_at.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return rows


def count_conversation_messages(db: Session, thread_id: str) -> int:
    return (
        db.query(func.count(ConversationMessageModel.id))
        .filter(ConversationMessageModel.thread_id == thread_id)
        .scalar()
        or 0
    )


def clear_conversation_messages(
    db: Session,
    *,
    circuit_id: Optional[str] = None,
    thread_id: Optional[str] = None,
) -> int:
    """Delete conversation messages matching circuit_id and/or thread_id."""
    query = db.query(ConversationMessageModel)
    if circuit_id is not None:
        query = query.filter(ConversationMessageModel.circuit_id == circuit_id)
    if thread_id is not None:
        query = query.filter(ConversationMessageModel.thread_id == thread_id)
    deleted = query.delete(synchronize_session=False)
    db.commit()
    return int(deleted)


# ── Phase 4: Agent rate limiting & usage repository ───────────────────────────

def record_agent_usage(
    db: Session,
    *,
    session_id: str,
    provider: str,
    model: str,
    tokens_used: int = 0,
    latency_ms: int = 0,
    status: str = "success",
    error_message: Optional[str] = None,
    circuit_id: Optional[str] = None,
) -> AgentRateLimitModel:
    record = AgentRateLimitModel(
        id=str(uuid.uuid4()),
        session_id=session_id,
        circuit_id=circuit_id,
        provider=provider,
        model=model,
        tokens_used=tokens_used,
        latency_ms=latency_ms,
        status=status,
        error_message=error_message,
        created_at=_utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def count_user_requests_since(db: Session, session_id: str, since: datetime) -> int:
    return int(
        db.query(func.count(AgentRateLimitModel.id))
        .filter(
            AgentRateLimitModel.session_id == session_id,
            AgentRateLimitModel.status == "success",
            AgentRateLimitModel.created_at >= since,
        )
        .scalar()
        or 0
    )


def count_global_requests_since(db: Session, since: datetime) -> int:
    return int(
        db.query(func.count(AgentRateLimitModel.id))
        .filter(
            AgentRateLimitModel.status == "success",
            AgentRateLimitModel.created_at >= since,
        )
        .scalar()
        or 0
    )


def sum_global_tokens_since(db: Session, since: datetime) -> int:
    return int(
        db.query(func.coalesce(func.sum(AgentRateLimitModel.tokens_used), 0))
        .filter(
            AgentRateLimitModel.status == "success",
            AgentRateLimitModel.created_at >= since,
        )
        .scalar()
        or 0
    )


# ── Phase 5: Agent executions, live activity events & human approvals ─────────

def create_agent_execution(
    db: Session,
    *,
    circuit_id: str,
    project_id: str,
    session_id: str,
    thread_id: str,
    user_message: str,
    circuit_version_start: int,
    checkpoint_ref: Optional[str] = None,
    execution_id: Optional[str] = None,
) -> AgentExecutionModel:
    row = AgentExecutionModel(
        execution_id=execution_id or str(uuid.uuid4()),
        circuit_id=circuit_id,
        project_id=project_id,
        session_id=session_id,
        thread_id=thread_id,
        status="running",
        user_message=user_message,
        circuit_version_start=circuit_version_start,
        checkpoint_ref=checkpoint_ref or thread_id,
        nodes_visited_json=[],
        tool_calls_json=[],
        created_at=_utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def update_agent_execution(
    db: Session,
    execution_id: str,
    **fields: object,
) -> Optional[AgentExecutionModel]:
    row = (
        db.query(AgentExecutionModel)
        .filter(AgentExecutionModel.execution_id == execution_id)
        .first()
    )
    if row is None:
        return None
    for key, value in fields.items():
        if hasattr(row, key):
            setattr(row, key, value)
            if key.endswith("_json"):
                flag_modified(row, key)
    if fields.get("status") in ("completed", "failed", "awaiting_approval") and row.completed_at is None:
        row.completed_at = _utcnow()
    db.commit()
    db.refresh(row)
    return row


def get_agent_execution(db: Session, execution_id: str) -> Optional[AgentExecutionModel]:
    return (
        db.query(AgentExecutionModel)
        .filter(AgentExecutionModel.execution_id == execution_id)
        .first()
    )


def list_agent_executions(
    db: Session,
    circuit_id: str,
    *,
    session_id: Optional[str] = None,
    limit: int = 30,
    offset: int = 0,
) -> tuple[list[AgentExecutionModel], int]:
    base = db.query(AgentExecutionModel).filter(AgentExecutionModel.circuit_id == circuit_id)
    if session_id is not None:
        base = base.filter(AgentExecutionModel.session_id == session_id)
    total = int(base.count())
    items = (
        base.order_by(AgentExecutionModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return items, total


def append_agent_activity_event(
    db: Session,
    *,
    execution_id: str,
    circuit_id: str,
    session_id: str,
    event_type: str,
    title: str,
    status: str,
    description: str,
    tool_name: Optional[str] = None,
    duration_ms: Optional[int] = None,
    circuit_version: Optional[int] = None,
    operation_id: Optional[str] = None,
    details_json: Optional[dict] = None,
) -> AgentActivityEventModel:
    event = AgentActivityEventModel(
        event_id=str(uuid.uuid4()),
        execution_id=execution_id,
        circuit_id=circuit_id,
        session_id=session_id,
        event_type=event_type,
        title=title,
        status=status,
        description=description,
        tool_name=tool_name,
        duration_ms=duration_ms,
        circuit_version=circuit_version,
        operation_id=operation_id,
        details_json=details_json,
        created_at=_utcnow(),
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def list_agent_activity_events(
    db: Session,
    circuit_id: str,
    *,
    session_id: Optional[str] = None,
    execution_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[AgentActivityEventModel], int]:
    base = db.query(AgentActivityEventModel).filter(AgentActivityEventModel.circuit_id == circuit_id)
    if session_id is not None:
        base = base.filter(AgentActivityEventModel.session_id == session_id)
    if execution_id is not None:
        base = base.filter(AgentActivityEventModel.execution_id == execution_id)
    total = int(base.count())
    items = (
        base.order_by(AgentActivityEventModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items.reverse()
    return items, total


def create_agent_approval(
    db: Session,
    *,
    execution_id: str,
    circuit_id: str,
    project_id: str,
    session_id: str,
    operation_type: str,
    summary: str,
    base_version: int,
    operations_json: list[dict],
    proposed_circuit_json: dict,
    diff_json: dict,
    validation_json: dict,
    consequences_json: list[str],
    approval_id: Optional[str] = None,
) -> AgentApprovalRequestModel:
    approval = AgentApprovalRequestModel(
        approval_id=approval_id or str(uuid.uuid4()),
        execution_id=execution_id,
        circuit_id=circuit_id,
        project_id=project_id,
        session_id=session_id,
        operation_type=operation_type,
        summary=summary,
        base_version=base_version,
        status="pending",
        operations_json=operations_json,
        proposed_circuit_json=proposed_circuit_json,
        diff_json=diff_json,
        validation_json=validation_json,
        consequences_json=consequences_json,
        created_at=_utcnow(),
    )
    db.add(approval)
    db.commit()
    db.refresh(approval)
    return approval


def get_agent_approval(db: Session, approval_id: str) -> Optional[AgentApprovalRequestModel]:
    return (
        db.query(AgentApprovalRequestModel)
        .filter(AgentApprovalRequestModel.approval_id == approval_id)
        .first()
    )


def list_agent_approvals(
    db: Session,
    circuit_id: str,
    *,
    session_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
) -> list[AgentApprovalRequestModel]:
    query = db.query(AgentApprovalRequestModel).filter(
        AgentApprovalRequestModel.circuit_id == circuit_id
    )
    if session_id is not None:
        query = query.filter(AgentApprovalRequestModel.session_id == session_id)
    if status is not None:
        query = query.filter(AgentApprovalRequestModel.status == status)
    return query.order_by(AgentApprovalRequestModel.created_at.desc()).limit(limit).all()


def transition_agent_approval_status(
    db: Session,
    *,
    approval_id: str,
    expected_status: str,
    new_status: str,
    decided_by_session_id: Optional[str] = None,
    decision_reason: Optional[str] = None,
    applied_version: Optional[int] = None,
    simulation_id: Optional[str] = None,
) -> Optional[AgentApprovalRequestModel]:
    """
    Atomically transition an approval request only if its current status matches
    `expected_status`. Prevents duplicate execution under retries/concurrency.
    """
    update_values: dict[str, object] = {
        "status": new_status,
        "decided_at": _utcnow(),
    }
    if decided_by_session_id is not None:
        update_values["decided_by_session_id"] = decided_by_session_id
    if decision_reason is not None:
        update_values["decision_reason"] = decision_reason
    if applied_version is not None:
        update_values["applied_version"] = applied_version
    if simulation_id is not None:
        update_values["simulation_id"] = simulation_id

    updated = (
        db.query(AgentApprovalRequestModel)
        .filter(
            AgentApprovalRequestModel.approval_id == approval_id,
            AgentApprovalRequestModel.status == expected_status,
        )
        .update(update_values, synchronize_session=False)
    )
    db.commit()
    if updated == 0:
        return None
    return get_agent_approval(db, approval_id)


def invalidate_stale_pending_approvals(
    db: Session,
    circuit_id: str,
    current_version: int,
) -> list[AgentApprovalRequestModel]:
    """Mark pending approvals whose base_version != current_version as invalidated."""
    stale = (
        db.query(AgentApprovalRequestModel)
        .filter(
            AgentApprovalRequestModel.circuit_id == circuit_id,
            AgentApprovalRequestModel.status == "pending",
            AgentApprovalRequestModel.base_version != current_version,
        )
        .all()
    )
    if not stale:
        return []
    now = _utcnow()
    for row in stale:
        row.status = "invalidated"
        row.decision_reason = (
            f"Circuit changed from v{row.base_version} to v{current_version} before approval."
        )
        row.decided_at = now
    db.commit()
    for row in stale:
        db.refresh(row)
    return stale


# ── Phase 6: Session lifecycle ledger ─────────────────────────────────────────

def create_or_touch_user_session(
    db: Session,
    session_id: str,
    *,
    ttl_hours: int = 168,
    user_agent: Optional[str] = None,
) -> UserSessionModel:
    now = _utcnow()
    expires = now + timedelta(hours=max(1, ttl_hours))
    row = db.query(UserSessionModel).filter(UserSessionModel.session_id == session_id).first()
    if row is None:
        row = UserSessionModel(
            session_id=session_id,
            created_at=now,
            expires_at=expires,
            last_seen_at=now,
            revoked_at=None,
            user_agent=(user_agent or "")[:256] if user_agent else None,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return row
    if row.revoked_at is None and row.expires_at >= now:
        row.last_seen_at = now
        row.expires_at = expires
        db.commit()
        db.refresh(row)
    return row


def get_user_session(db: Session, session_id: str) -> Optional[UserSessionModel]:
    return db.query(UserSessionModel).filter(UserSessionModel.session_id == session_id).first()


def touch_user_session_if_stale(db: Session, row: UserSessionModel) -> None:
    now = _utcnow()
    if (now - row.last_seen_at).total_seconds() >= 60:
        row.last_seen_at = now
        db.commit()


def revoke_user_session(db: Session, session_id: str) -> UserSessionModel:
    now = _utcnow()
    row = get_user_session(db, session_id)
    if row is None:
        row = UserSessionModel(
            session_id=session_id,
            created_at=now,
            expires_at=now,
            last_seen_at=now,
            revoked_at=now,
        )
        db.add(row)
    else:
        row.revoked_at = now
    db.commit()
    db.refresh(row)
    return row


def count_active_user_sessions(db: Session) -> int:
    now = _utcnow()
    return int(
        db.query(func.count(UserSessionModel.session_id))
        .filter(
            UserSessionModel.revoked_at.is_(None),
            UserSessionModel.expires_at >= now,
        )
        .scalar()
        or 0
    )


def update_user_session_llm(
    db: Session,
    session_id: str,
    *,
    provider: Optional[str],
    model: Optional[str],
    ttl_hours: int = 168,
    user_agent: Optional[str] = None,
) -> UserSessionModel:
    row = create_or_touch_user_session(
        db,
        session_id,
        ttl_hours=ttl_hours,
        user_agent=user_agent,
    )
    row.llm_provider = provider
    row.llm_model = model
    db.commit()
    db.refresh(row)
    return row
