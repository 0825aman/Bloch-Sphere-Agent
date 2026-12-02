# QubitLab Database Backup & Recovery Guide

QubitLab persists canonical projects, circuits, mutation history, simulation results, session lifecycle records, agent conversations, activity events, approvals, and LangGraph SQLite checkpoints in SQLite (`WAL` mode + `PRAGMA busy_timeout=5000` + `PRAGMA foreign_keys=ON`), or PostgreSQL via `DATABASE_URL`.

---

## 1. Online SQLite Backup Utility (`app/db/backup.py`)

Because SQLite runs in **WAL** (`Write-Ahead Logging`) mode, copying `.db` files via `cp` while the FastAPI server is serving live traffic can miss uncheckpointed frames in `-wal` / `-shm` and produce corrupt snapshots.

[`backend/app/db/backup.py`](backend/app/db/backup.py) avoids corruption by:
1. Using Python stdlib **`sqlite3.Connection.backup()`** (online consistent page copy safe alongside active readers/writers).
2. Immediately verifying the created backup with **`PRAGMA integrity_check`** (raises `RuntimeError` and deletes any invalid file if `!= "ok"`).
3. Enforcing retention pruning (`DB_BACKUP_RETENTION`, default `5` newest archives).
4. Automatically saving a pre-restore safety snapshot before atomically replacing a live target database (`os.replace`).

---

## 2. CLI Commands (`backend/scripts/backup_db.py`)

Run from `backend/`:

```bash
# Create an online, integrity-checked backup in DB_BACKUP_DIR (default ./data/backups)
python scripts/backup_db.py backup
python scripts/backup_db.py backup --backup-dir /var/data/backups --retention 5

# Verify any live database or backup snapshot via PRAGMA integrity_check
python scripts/backup_db.py verify ./data/backups/qubitlab-backup-20261202-141533-999079.db

# Restore database safely from a verified snapshot (creates pre-restore safety copy automatically)
python scripts/backup_db.py restore ./data/backups/qubitlab-backup-20261202-141533-999079.db
```

### Verified CLI Output
Tested against an isolated copy of `backend/data/qubitlab.db`:
```text
Backup created & verified: data\test_cli_backup\archives\qubitlab-backup-20261202-141533-999079.db
Integrity check (...): OK
Restored ...\src.db from ...\qubitlab-backup-20261202-141533-999079.db (safety snapshot: ...\pre-restore-safety-20261202-141538-837572.db)
```
Automated unit coverage: [`backend/tests/unit/test_backup_recovery.py`](backend/tests/unit/test_backup_recovery.py) verifies backup creation, integrity checking, retention pruning, corruption simulation, and full row recovery.

---

## 3. Production Hosting Recovery Matrix

| Deployment Type | Backup Strategy | Restore / Failover |
|---|---|---|
| **Render Free Tier** | Ephemeral filesystem (stateless trial) | Users export circuits via `Export -> OpenQASM / JSON / Execution Report` before session expiry |
| **Render Starter + Persistent Disk (`/var/data`)** | Scheduled Render cron / Shell running `python scripts/backup_db.py backup --backup-dir /var/data/backups` + Render Disk snapshots | `python scripts/backup_db.py restore <archive>` followed by service restart |
| **External PostgreSQL (`NEON` / `Supabase` / Render PG)** | Managed provider PITR / `pg_dump` | Re-point `DATABASE_URL` or restore dump via `psql` |
| **Docker Compose (`docker-compose.yml`)** | Execute `docker compose exec backend python scripts/backup_db.py backup` inside `qubitlab-data` volume | Copy snapshot / restore via CLI |
