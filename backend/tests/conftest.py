"""Pytest session initialization & database isolation for QubitLab backend tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_DATA_DIR = _BACKEND_DIR / "data"
_DATA_DIR.mkdir(parents=True, exist_ok=True)
_TEST_DB = _DATA_DIR / "pytest_qubitlab.db"

# Ensure pytest uses an isolated test database instead of polluting the user's live data/qubitlab.db.
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"
os.environ["AGENT_CHECKPOINT_DB_PATH"] = str(_TEST_DB)
os.environ.setdefault("AGENT_MAX_REQUESTS_PER_DAY_GLOBAL", "500")
os.environ.setdefault("AGENT_MAX_REQUESTS_PER_USER_PER_HOUR", "100")

for _suffix in ("", "-wal", "-shm"):
    _candidate = Path(f"{_TEST_DB}{_suffix}")
    if _candidate.exists():
        try:
            _candidate.unlink()
        except OSError:
            pass

from app.db.database import create_tables  # noqa: E402


@pytest.fixture(autouse=True, scope="session")
def ensure_test_database_schema() -> None:
    """Ensure SQLite tables and compat columns exist for isolated pytest runs."""
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    create_tables()
