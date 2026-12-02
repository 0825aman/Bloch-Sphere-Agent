"""
CLI script for QubitLab database backup, integrity verification, and restore.

Usage:
    python scripts/backup_db.py backup
    python scripts/backup_db.py verify ./data/qubitlab.db
    python scripts/backup_db.py restore ./data/backups/qubitlab-backup-....db
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.db.backup import (
    backup_sqlite_database,
    restore_sqlite_database,
    verify_sqlite_integrity,
)


def _resolve_sqlite_path() -> Path:
    url = settings.database_url
    if not url.startswith("sqlite:///"):
        raise RuntimeError(f"Online SQLite backup only supports sqlite:/// URLs (got {url})")
    raw_path = url.removeprefix("sqlite:///")
    return Path(raw_path).resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description="QubitLab SQLite backup/restore CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_bak = sub.add_parser("backup", help="Create verified online backup")
    p_bak.add_argument("--retention", type=int, default=settings.db_backup_retention)
    p_bak.add_argument("--backup-dir", type=Path, default=Path(settings.db_backup_dir))

    p_ver = sub.add_parser("verify", help="Verify SQLite integrity")
    p_ver.add_argument("path", type=Path, nargs="?", default=None)

    p_res = sub.add_parser("restore", help="Restore database from verified backup")
    p_res.add_argument("backup_file", type=Path)
    p_res.add_argument("--no-safety", action="store_true")

    args = parser.parse_args()
    db_path = _resolve_sqlite_path()

    if args.cmd == "backup":
        dest = backup_sqlite_database(db_path, args.backup_dir, retention=args.retention)
        print(f"Backup created & verified: {dest}")
        return 0

    if args.cmd == "verify":
        target = args.path or db_path
        ok = verify_sqlite_integrity(target)
        print(f"Integrity check ({target}): {'OK' if ok else 'FAILED'}")
        return 0 if ok else 1

    if args.cmd == "restore":
        safety = restore_sqlite_database(
            args.backup_file,
            db_path,
            create_safety_snapshot=not args.no_safety,
        )
        print(f"Restored {db_path} from {args.backup_file} (safety snapshot: {safety})")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
