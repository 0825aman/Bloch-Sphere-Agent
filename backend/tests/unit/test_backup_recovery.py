"""Unit tests for Phase 6 SQLite online backup, retention pruning, and restoration."""

from __future__ import annotations

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.circuit.models import Circuit, GateType
from app.core.circuit.mutations import CircuitMutationService
from app.db import repositories as repo
from app.db.backup import (
    backup_sqlite_database,
    restore_sqlite_database,
    verify_sqlite_integrity,
)
from app.db.database import Base


def test_backup_restore_and_retention(tmp_path: Path):
    db_file = tmp_path / "prod.db"
    backup_dir = tmp_path / "backups"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)

    # Populate sample data
    s = Session()
    proj = repo.create_project(s, "Backup Project", owner_session_id="sess-bak")
    c = Circuit.empty(proj.project_id, "Bell Backup", 2)
    row = repo.create_circuit(s, proj.project_id, c.name, c.model_dump(mode="json"), owner_session_id="sess-bak")
    c.circuit_id = row.circuit_id
    repo.update_circuit(s, row.circuit_id, c.model_dump(mode="json"), 1)
    svc = CircuitMutationService(s)
    c, _ = svc.add_gate(c, GateType.H, "q0", step=0)
    s.close()
    engine.dispose()

    # Create 4 backups with retention=2 -> only 2 most recent remain
    created_backups: list[Path] = []
    for _ in range(4):
        created_backups.append(backup_sqlite_database(db_file, backup_dir, retention=2))
    assert len(list(backup_dir.glob("qubitlab-backup-*.db"))) == 2
    latest_bak = created_backups[-1]
    assert verify_sqlite_integrity(latest_bak) is True

    # Simulate accidental deletion of circuit record
    engine2 = create_engine(f"sqlite:///{db_file.as_posix()}")
    s2 = sessionmaker(bind=engine2)()
    assert repo.delete_circuit(s2, c.circuit_id) is True
    assert repo.get_circuit(s2, c.circuit_id) is None
    s2.close()
    engine2.dispose()

    # Restore from verified backup and assert intact recovery
    safety = restore_sqlite_database(latest_bak, db_file)
    assert safety is not None and safety.exists()

    engine3 = create_engine(f"sqlite:///{db_file.as_posix()}")
    s3 = sessionmaker(bind=engine3)()
    recovered = repo.get_circuit(s3, c.circuit_id)
    assert recovered is not None
    assert recovered.version == 2
    assert len(recovered.circuit_json["gates"]) == 1
    assert len(repo.get_circuit_history(s3, c.circuit_id)) == 1
    s3.close()
    engine3.dispose()
