"""Unit tests for Phase 5 DB schema, repositories, Alembic migration 0004, and ownership."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import HTTPException
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import (
    enforce_owner_access,
    enforce_session_record_access,
)
from app.db.database import Base
from app.db import repositories


def test_alembic_0004_upgrade_and_downgrade(tmp_path: Path):
    """Verify 0004_phase5_agentic upgrades cleanly from 0003_phase4_agent and downgrades."""
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "app/db/migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    # Simulate an existing Phase 1-4 database by upgrading 0001 and 0002..0003 heads
    command.upgrade(alembic_cfg, "0001")
    command.upgrade(alembic_cfg, "0003_phase4_agent")
    command.upgrade(alembic_cfg, "0004_phase5_agentic")
    command.upgrade(alembic_cfg, "0005_phase6_production")

    engine = create_engine(db_url)
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    assert "agent_executions" in tables
    assert "agent_activity_events" in tables
    assert "agent_approval_requests" in tables
    assert "user_sessions" in tables

    project_cols = {c["name"] for c in insp.get_columns("projects")}
    circuit_cols = {c["name"] for c in insp.get_columns("circuits")}
    run_cols = {c["name"] for c in insp.get_columns("execution_runs")}
    assert "owner_session_id" in project_cols
    assert "owner_session_id" in circuit_cols
    assert {"run_type", "result_json"}.issubset(run_cols)

    # Downgrade cleanly back through 0004 -> 0003_phase4_agent and re-upgrade
    command.downgrade(alembic_cfg, "0003_phase4_agent")
    insp_after_down = inspect(engine)
    tables_down = set(insp_after_down.get_table_names())
    assert "agent_executions" not in tables_down
    assert "agent_activity_events" not in tables_down
    assert "agent_approval_requests" not in tables_down
    assert "user_sessions" not in tables_down
    assert "owner_session_id" not in {c["name"] for c in insp_after_down.get_columns("circuits")}

    command.upgrade(alembic_cfg, "0005_phase6_production")
    engine.dispose()


def test_alembic_fresh_upgrade_head_single_branch(tmp_path: Path):
    """Verify `alembic upgrade head` works cleanly from empty DB with one single head."""
    fresh_db = tmp_path / "fresh_head.db"
    backend_dir = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "app/db/migrations"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{fresh_db.as_posix()}")

    command.upgrade(cfg, "head")
    eng = create_engine(f"sqlite:///{fresh_db.as_posix()}")
    tables = set(inspect(eng).get_table_names())
    assert {
        "users",
        "email_verification_tokens",
        "projects",
        "circuits",
        "circuit_history",
        "simulation_results",
        "execution_runs",
        "conversation_messages",
        "agent_executions",
        "user_sessions",
    }.issubset(tables)
    assert {"owner_user_id", "description"}.issubset(
        {c["name"] for c in inspect(eng).get_columns("projects")}
    )
    assert "user_id" in {c["name"] for c in inspect(eng).get_columns("user_sessions")}
    command.downgrade(cfg, "0006_session_llm_preferences")
    assert "users" not in set(inspect(eng).get_table_names())
    command.upgrade(cfg, "head")
    eng.dispose()


def test_phase5_repositories_execution_activity_approval(tmp_path: Path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'repo.db').as_posix()}")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        proj = repositories.create_project(db, "Owned Project", owner_session_id="sess-a")
        circ = repositories.create_circuit(
            db,
            proj.project_id,
            "Bell Circuit",
            {"circuit_id": "c1", "project_id": proj.project_id, "name": "Bell", "version": 1, "qubits": [], "gates": []},
            owner_session_id="sess-a",
        )
        assert len(repositories.list_projects(db, owner_session_id="sess-a")) == 1
        assert len(repositories.list_projects(db, owner_session_id="sess-b")) == 0

        exec_row = repositories.create_agent_execution(
            db,
            circuit_id=circ.circuit_id,
            project_id=proj.project_id,
            session_id="sess-a",
            thread_id=f"circuit_{circ.circuit_id}_sess_a",
            user_message="Add a Hadamard gate to q0",
            circuit_version_start=1,
        )
        evt = repositories.append_agent_activity_event(
            db,
            execution_id=exec_row.execution_id,
            circuit_id=circ.circuit_id,
            session_id="sess-a",
            event_type="approval_requested",
            title="Approval Requested",
            status="awaiting_approval",
            description="Staged H gate on q0 for user confirmation.",
            tool_name="add_gate",
            circuit_version=1,
        )
        assert evt.event_id

        approval = repositories.create_agent_approval(
            db,
            execution_id=exec_row.execution_id,
            circuit_id=circ.circuit_id,
            project_id=proj.project_id,
            session_id="sess-a",
            operation_type="add_gate",
            summary="Add H gate to q0 at step 0",
            base_version=1,
            operations_json=[{"action": "add_gate", "gate_type": "H", "target_qubit_id": "q0", "step": 0}],
            proposed_circuit_json={"version": 1, "gates": [{"gate_id": "g1"}]},
            diff_json={"added_gates": [{"gate_id": "g1"}]},
            validation_json={"is_valid": True, "errors": [], "warnings": []},
            consequences_json=["Places qubit q0 into equal superposition."],
        )
        # First atomic transition succeeds; second replay returns None
        first = repositories.transition_agent_approval_status(
            db,
            approval_id=approval.approval_id,
            expected_status="pending",
            new_status="approved",
            decided_by_session_id="sess-a",
            applied_version=2,
        )
        assert first is not None and first.status == "approved"
        replay = repositories.transition_agent_approval_status(
            db,
            approval_id=approval.approval_id,
            expected_status="pending",
            new_status="approved",
            decided_by_session_id="sess-a",
            applied_version=3,
        )
        assert replay is None

        events, total_ev = repositories.list_agent_activity_events(
            db, circ.circuit_id, session_id="sess-a"
        )
        assert total_ev == 1
        assert events[0].event_id == evt.event_id
    finally:
        db.close()
        engine.dispose()


def test_ownership_enforcement_guards():
    # Unowned legacy resource permits callers
    enforce_owner_access(None, None)
    enforce_owner_access(None, "sess-1")

    # Owned resource requires matching session
    enforce_owner_access("sess-1", "sess-1")
    with pytest.raises(HTTPException) as exc1:
        enforce_owner_access("sess-1", "sess-2")
    assert exc1.value.status_code == 403

    with pytest.raises(HTTPException) as exc2:
        enforce_owner_access("sess-1", None)
    assert exc2.value.status_code == 403

    # Session record isolation
    enforce_session_record_access("sess-a", "sess-a")
    with pytest.raises(HTTPException) as exc3:
        enforce_session_record_access("sess-a", "sess-b")
    assert exc3.value.status_code == 403


def test_alembic_0008_user_onboarding_backfills_existing_users(tmp_path: Path):
    """Existing users created prior to 0008 backfill to TRUE; new users default to FALSE."""
    from sqlalchemy import text

    db_file = tmp_path / "onboarding_mig.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    backend_dir = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "app/db/migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "0007_auth_users_and_projects")
    eng = create_engine(db_url)
    try:
        with eng.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (user_id, email, full_name, auth_provider, is_email_verified) "
                    "VALUES ('usr_legacy', 'legacy@quantum.dev', 'Legacy User', 'email', 1)"
                )
            )

        command.upgrade(cfg, "head")
        assert "has_completed_onboarding" in {
            c["name"] for c in inspect(eng).get_columns("users")
        }

        with eng.begin() as conn:
            legacy_val = conn.execute(
                text("SELECT has_completed_onboarding FROM users WHERE user_id = 'usr_legacy'")
            ).scalar_one()
            assert bool(legacy_val) is True

            # Insert new user relying on server default -> must start with FALSE (0)
            conn.execute(
                text(
                    "INSERT INTO users (user_id, email, full_name, auth_provider, is_email_verified) "
                    "VALUES ('usr_fresh', 'fresh@quantum.dev', 'Fresh User', 'email', 1)"
                )
            )
            fresh_val = conn.execute(
                text("SELECT has_completed_onboarding FROM users WHERE user_id = 'usr_fresh'")
            ).scalar_one()
            assert bool(fresh_val) is False

        command.downgrade(cfg, "0007_auth_users_and_projects")
        assert "has_completed_onboarding" not in {
            c["name"] for c in inspect(eng).get_columns("users")
        }
        command.upgrade(cfg, "head")
    finally:
        eng.dispose()
