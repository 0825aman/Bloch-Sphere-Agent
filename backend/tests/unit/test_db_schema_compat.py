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
