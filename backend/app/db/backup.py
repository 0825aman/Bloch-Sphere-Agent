"""
Online SQLite Backup, Integrity Check, and Restoration Utility — Phase 6.

Uses SQLite's built-in online backup API (`sqlite3.Connection.backup`), which
produces consistent point-in-time snapshots even under active WAL concurrency.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Optional


def _remove_wal_sidecars(db_path: Path) -> None:
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{db_path}{suffix}")
        if sidecar.exists():
            sidecar.unlink()


def verify_sqlite_integrity(db_path: Path) -> bool:
    """Run SQLite `PRAGMA integrity_check` and return True iff `'ok'`."""
    if not db_path.exists():
        return False
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute("PRAGMA integrity_check").fetchall()
        return len(rows) == 1 and str(rows[0][0]).lower() == "ok"
    finally:
        conn.close()


def backup_sqlite_database(
    source_db: Path,
    backup_dir: Path,
    *,
    retention: int = 5,
    prefix: str = "qubitlab-backup",
) -> Path:
    """
    Create a verified consistent SQLite backup in `backup_dir` and enforce
    backup count retention pruning (oldest removed first).
    """
    if not source_db.exists():
        raise FileNotFoundError(f"Source database does not exist: {source_db}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    dest = backup_dir / f"{prefix}-{ts}.db"

    src_conn = sqlite3.connect(str(source_db))
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()

    if not verify_sqlite_integrity(dest):
        if dest.exists():
            dest.unlink()
        raise RuntimeError(f"Backup integrity check failed for {dest}")

    if retention > 0:
        existing = sorted(
            backup_dir.glob(f"{prefix}-*.db"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for stale in existing[retention:]:
            stale.unlink(missing_ok=True)
            _remove_wal_sidecars(stale)

    return dest


def restore_sqlite_database(
    backup_file: Path,
    target_db: Path,
    *,
    create_safety_snapshot: bool = True,
) -> Optional[Path]:
    """
    Validate `backup_file` integrity and restore it atomically into `target_db`.
    Returns path to pre-restore safety snapshot if created.
    """
    if not backup_file.exists():
        raise FileNotFoundError(f"Backup file does not exist: {backup_file}")
    if not verify_sqlite_integrity(backup_file):
        raise ValueError(f"Backup file failed PRAGMA integrity_check: {backup_file}")

    safety_path: Optional[Path] = None
    if create_safety_snapshot and target_db.exists():
        safety_dir = target_db.parent / "backups"
        safety_path = backup_sqlite_database(
            target_db,
            safety_dir,
            retention=10,
            prefix="pre-restore-safety",
        )

    target_db.parent.mkdir(parents=True, exist_ok=True)
    _remove_wal_sidecars(target_db)

    src_conn = sqlite3.connect(str(backup_file))
    dst_conn = sqlite3.connect(str(target_db))
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()

    if not verify_sqlite_integrity(target_db):
        raise RuntimeError("Restored database failed post-restore integrity verification.")

    return safety_path
