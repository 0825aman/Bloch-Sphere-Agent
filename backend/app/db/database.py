"""
SQLAlchemy database setup.
Uses SQLite by default (embedded, zero-infrastructure).
WAL mode is enabled for concurrent reads.
Designed with a migration seam: changing DATABASE_URL to PostgreSQL
requires no code changes — only an Alembic migration run.
"""

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.engine import Engine

from app.config import settings

# SQLAlchemy engine
# check_same_thread=False is required for SQLite in a multi-threaded FastAPI context.
connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=False,
)

# Enable WAL mode and busy timeout for SQLite concurrency & durability
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):  # type: ignore[misc]
    if settings.database_url.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency for database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


_SQLITE_COMPAT_COLUMNS: dict[str, dict[str, str]] = {
    "projects": {
        "description": "TEXT",
        "owner_user_id": "VARCHAR",
        "owner_session_id": "VARCHAR",
    },
    "circuits": {
        "owner_user_id": "VARCHAR",
        "owner_session_id": "VARCHAR",
    },
    "execution_runs": {
        "run_type": "VARCHAR NOT NULL DEFAULT 'statevector'",
        "result_json": "JSON",
    },
    "simulation_results": {
        "step_index": "INTEGER",
        "run_id": "VARCHAR",
    },
    "user_sessions": {
        "user_id": "VARCHAR",
        "llm_provider": "VARCHAR",
        "llm_model": "VARCHAR",
    },
    "users": {
        "has_completed_onboarding": "BOOLEAN NOT NULL DEFAULT 0",
    },
}


def ensure_sqlite_compat_columns(target_engine: Engine) -> None:
    """Add nullable/compat columns introduced in later phases to pre-existing SQLite tables."""
    if target_engine.dialect.name != "sqlite":
        return

    with target_engine.begin() as conn:
        existing_tables = {
            row[0]
            for row in conn.execute(
                text("SELECT name FROM sqlite_master WHERE type='table'")
            ).fetchall()
        }
        for table_name, columns in _SQLITE_COMPAT_COLUMNS.items():
            if table_name not in existing_tables:
                continue
            existing_cols = {
                row[1]
                for row in conn.execute(
                    text(f"PRAGMA table_info({table_name})")
                ).fetchall()
            }
            for col_name, col_type in columns.items():
                if col_name not in existing_cols:
                    conn.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}")
                    )
                    # Backfill pre-existing accounts to completed so legacy users are not forced into the tour.
                    if table_name == "users" and col_name == "has_completed_onboarding":
                        conn.execute(text("UPDATE users SET has_completed_onboarding = 1"))


_COMPAT_INDEX_SQL: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS idx_history_circuit_version ON circuit_history (circuit_id, to_version)",
    "CREATE INDEX IF NOT EXISTS idx_sim_circuit_ver_time ON simulation_results (circuit_id, circuit_version, simulated_at)",
    "CREATE INDEX IF NOT EXISTS idx_exec_runs_circuit_time ON execution_runs (circuit_id, run_type, started_at)",
)


def ensure_compat_indexes(target_engine: Engine) -> None:
    """Create Phase 6 composite performance indexes idempotently."""
    with target_engine.begin() as conn:
        for stmt in _COMPAT_INDEX_SQL:
            conn.execute(text(stmt))


def ping_database(target_engine: Engine = engine) -> bool:
    """Return True if database accepts a trivial query, False otherwise."""
    try:
        with target_engine.connect() as conn:
            conn.execute(text("SELECT 1")).scalar()
        return True
    except Exception:
        from app.core.observability.metrics import metrics
        metrics.record_db_error()
        return False


def create_tables() -> None:
    """Create all tables (used on startup; Alembic manages migrations in production)."""
    import app.db.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_compat_columns(engine)
    ensure_sqlite_compat_columns(engine)
    ensure_compat_indexes(engine)
