"""Unit tests for Phase 4 Layer B ContextAssembler."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.agent.context import ContextAssembler
from app.core.circuit.models import Circuit, Gate, GateParameter, GatePosition, GateType
from app.core.circuit.mutations import CircuitMutationService
from app.core.simulation.engine import simulate_circuit
from app.db import repositories as repo
from app.db.database import Base

TEST_DB_URL = "sqlite:///:memory:"


@pytest.fixture
def db():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _create_persisted_circuit(db, name: str, num_qubits: int) -> Circuit:
    proj = repo.create_project(db, "TestProject")
    c = Circuit.empty(project_id=proj.project_id, name=name, num_qubits=num_qubits)
    row = repo.create_circuit(db, proj.project_id, c.name, c.model_dump(mode="json"))
    c.circuit_id = row.circuit_id
    repo.update_circuit(db, row.circuit_id, c.model_dump(mode="json"), 1)
    return c


def test_context_assembler_bell_state(db):
    c = _create_persisted_circuit(db, "Bell State", 2)
    svc = CircuitMutationService(db)
    c, _ = svc.add_gate(c, GateType.H, "q0", step=0)
    c, _ = svc.add_gate(c, GateType.CNOT, "q1", step=1, control_qubit_id="q0")

    sim = simulate_circuit(c)
    repo.save_simulation_result(db, c.circuit_id, c.version, sim.model_dump(mode="json"))

    assembler = ContextAssembler(db, token_budget=2000)
    ctx = assembler.assemble(c.circuit_id, selected_qubit="q0")
    prompt_text = assembler.to_prompt_text(ctx)

    assert ctx.num_qubits == 2
    assert ctx.gate_count == 2
    assert ctx.has_controlled_gates is True
    assert ctx.simulation_status == "completed"
    assert "H(q0)" in ctx.gate_summary
    assert "CNOT(q0→q1)" in ctx.gate_summary
    assert "|00⟩=50.0%" in ctx.statevector_summary
    assert "|11⟩=50.0%" in ctx.statevector_summary
    assert "Entangled" in ctx.entanglement_summary
    assert assembler.estimate_tokens(prompt_text) < 500


def test_context_assembler_ghz_state(db):
    c = _create_persisted_circuit(db, "GHZ", 3)
    svc = CircuitMutationService(db)
    c, _ = svc.add_gate(c, GateType.H, "q0", step=0)
    c, _ = svc.add_gate(c, GateType.CNOT, "q1", step=1, control_qubit_id="q0")
    c, _ = svc.add_gate(c, GateType.CNOT, "q2", step=2, control_qubit_id="q0")

    sim = simulate_circuit(c)
    repo.save_simulation_result(db, c.circuit_id, c.version, sim.model_dump(mode="json"))

    ctx = ContextAssembler(db).assemble(c.circuit_id)
    assert ctx.num_qubits == 3
    assert "|000⟩=50.0%" in ctx.statevector_summary
    assert "|111⟩=50.0%" in ctx.statevector_summary


def test_context_assembler_empty_circuit(db):
    c = _create_persisted_circuit(db, "Empty", 1)
    ctx = ContextAssembler(db).assemble(c.circuit_id)
    assert ctx.gate_count == 0
    assert "empty" in ctx.gate_summary.lower()
    assert ctx.simulation_status == "not_run"


def test_context_assembler_stale_simulation(db):
    c = _create_persisted_circuit(db, "StaleTest", 2)
    sim = simulate_circuit(c)
    repo.save_simulation_result(db, c.circuit_id, c.version, sim.model_dump(mode="json"))

    # Mutate circuit without re-simulating
    svc = CircuitMutationService(db)
    c, _ = svc.add_gate(c, GateType.X, "q0", step=0)

    ctx = ContextAssembler(db).assemble(c.circuit_id)
    assert ctx.circuit_version == 2
    assert ctx.simulation_status == "stale"
    assert "stale" in ctx.statevector_summary.lower()


def test_context_assembler_with_validation_errors(db):
    c = _create_persisted_circuit(db, "Broken", 2)
    # Inject invalid CNOT (control == target) directly into stored circuit JSON
    c.gates.append(
        Gate(
            type=GateType.CNOT,
            targets=["q0"],
            controls=["q0"],
            parameters=GateParameter(),
            step=0,
            position=GatePosition(column=0, row=0),
        )
    )
    repo.update_circuit(db, c.circuit_id, c.model_dump(mode="json"), c.version + 1)

    ctx = ContextAssembler(db).assemble(c.circuit_id)
    assert any("CONTROL_EQUALS_TARGET" in issue for issue in ctx.validation_issues)


def test_context_assembler_large_circuit_within_token_budget(db):
    c = _create_persisted_circuit(db, "Large", 4)
    for step in range(40):
        c.gates.append(
            Gate(
                type=GateType.H,
                targets=[f"q{step % 4}"],
                controls=[],
                parameters=GateParameter(),
                step=step,
                position=GatePosition(column=step, row=step % 4),
            )
        )
    repo.update_circuit(db, c.circuit_id, c.model_dump(mode="json"), 2)

    assembler = ContextAssembler(db, token_budget=250)
    ctx = assembler.assemble(c.circuit_id)
    prompt_text = assembler.to_prompt_text(ctx)

    assert "40 gates" in ctx.gate_summary
    assert assembler.estimate_tokens(prompt_text) <= 255
