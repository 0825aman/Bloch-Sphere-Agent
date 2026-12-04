"""Unit tests for SQLite legacy schema backfill in app.db.database."""

from __future__ import annotations

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.database import ensure_sqlite_compat_columns
from app.db.models import SimulationResultModel


def test_ensure_sqlite_compat_columns_adds_missing_phase3_columns():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    try:
        with engine.begin() as conn:
            # Legacy Phase 1 simulation_results schema without step_index / run_id
            conn.execute(
                text(
                    """
                    CREATE TABLE simulation_results (
                        simulation_id VARCHAR PRIMARY KEY,
                        circuit_id VARCHAR NOT NULL,
                        circuit_version INTEGER NOT NULL,
                        result_json JSON NOT NULL,
                        simulated_at DATETIME NOT NULL
                    )
                    """
                )
            )

        ensure_sqlite_compat_columns(engine)
        # Verify idempotency on second call
        ensure_sqlite_compat_columns(engine)

        with engine.connect() as conn:
            cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(simulation_results)")).fetchall()
            }
        assert "step_index" in cols
        assert "run_id" in cols

        # Verify ORM queries referencing step_index/run_id execute without OperationalError
        Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        with Session() as db:
            rows = (
                db.query(SimulationResultModel)
                .filter(
                    SimulationResultModel.circuit_id == "missing",
                    SimulationResultModel.step_index.is_(None),
                )
                .all()
            )
            assert rows == []
    finally:
        engine.dispose()


def test_ensure_sqlite_compat_columns_adds_and_backfills_user_onboarding():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE users (
                        user_id VARCHAR PRIMARY KEY,
                        email VARCHAR NOT NULL,
                        full_name VARCHAR NOT NULL,
                        auth_provider VARCHAR NOT NULL DEFAULT 'email',
                        is_email_verified BOOLEAN NOT NULL DEFAULT 0,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
            )
            conn.execute(
                text(
                    "INSERT INTO users (user_id, email, full_name, is_email_verified) "
                    "VALUES ('usr_old', 'old@quantum.dev', 'Old User', 1)"
                )
            )

        ensure_sqlite_compat_columns(engine)
        ensure_sqlite_compat_columns(engine)

        with engine.begin() as conn:
            cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()
            }
            assert "has_completed_onboarding" in cols

            old_flag = conn.execute(
                text("SELECT has_completed_onboarding FROM users WHERE user_id = 'usr_old'")
            ).scalar_one()
            assert bool(old_flag) is True

            # Insert new user without specifying has_completed_onboarding -> must default FALSE (0)
            conn.execute(
                text(
                    "INSERT INTO users (user_id, email, full_name, is_email_verified) "
                    "VALUES ('usr_new', 'new@quantum.dev', 'New User', 1)"
                )
            )
            # Re-running compat helper must preserve new user's FALSE flag
            ensure_sqlite_compat_columns(engine)
            new_flag = conn.execute(
                text("SELECT has_completed_onboarding FROM users WHERE user_id = 'usr_new'")
            ).scalar_one()
            assert bool(new_flag) is False
    finally:
        engine.dispose()
