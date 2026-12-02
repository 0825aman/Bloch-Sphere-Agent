"""
Phase 4 Agent Q&A Evaluation Suite (10 Live-LLM Prompts).

Requires a live LLM provider (Groq with GROQ_API_KEY or local Ollama with
LLM_PROVIDER=ollama). Run explicitly via:
    pytest -m agent_eval -v

Skipped during offline unit/integration test runs unless RUN_AGENT_EVAL=1 is set.
"""

from __future__ import annotations

import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.core.agent.gateway import GatewayUnavailableError
from app.core.agent.graph import run_agent_turn
from app.core.agent.providers import ProviderFactory
from app.core.circuit.models import Circuit, GateType
from app.core.circuit.mutations import CircuitMutationService
from app.core.simulation.engine import simulate_circuit
from app.db import repositories as repo
from app.db.database import Base

pytestmark = pytest.mark.agent_eval

_EVAL_ENABLED = os.getenv("RUN_AGENT_EVAL", "").strip() == "1"


@pytest.fixture
def eval_db():
    if not _EVAL_ENABLED:
        pytest.skip("Live LLM evaluation skipped (set RUN_AGENT_EVAL=1 and run `pytest -m agent_eval`).")

    if not ProviderFactory.is_provider_configured(settings.llm_provider, settings) and not ProviderFactory.is_provider_configured("watsonx", settings):
        pytest.skip(
            f"Live LLM provider '{settings.llm_provider}' is not configured. "
            "Create backend/.env from backend/.env.example and set GROQ_API_KEY, "
            "or set LLM_PROVIDER=ollama with Ollama running."
        )

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def eval_bell_circuit(eval_db):
    proj = repo.create_project(eval_db, "EvalProject")
    c = Circuit.empty(project_id=proj.project_id, name="Bell Eval", num_qubits=2)
    row = repo.create_circuit(eval_db, proj.project_id, c.name, c.model_dump(mode="json"))
    c.circuit_id = row.circuit_id
    repo.update_circuit(eval_db, row.circuit_id, c.model_dump(mode="json"), 1)
    svc = CircuitMutationService(eval_db)
    c, _ = svc.add_gate(c, GateType.H, "q0", step=0)
    c, _ = svc.add_gate(c, GateType.CNOT, "q1", step=1, control_qubit_id="q0")
    sim = simulate_circuit(c)
    repo.save_simulation_result(eval_db, c.circuit_id, c.version, sim.model_dump(mode="json"))
    return c


@pytest.mark.parametrize(
    ("prompt", "expected_tokens"),
    [
        ("What does my current circuit do?", ["bell", "h", "cnot"]),
        ("What is the probability of measuring |00⟩?", ["50", "0.5"]),
        ("Is my circuit entangled?", ["entangled", "yes"]),
        ("Explain what the Hadamard gate does", ["superposition", "hadamard"]),
        ("What is the Bloch vector of q0?", ["0"]),
        ("How many qubits does my circuit have?", ["2"]),
        ("What is the purity of qubit 1?", ["0.5"]),
        ("Show me the state vector", ["0.707", "00", "11"]),
        ("Are there any validation errors?", ["no", "valid"]),
        ("What happens after the CNOT gate?", ["entangl", "00", "11"]),
    ],
)
def test_agent_qa_prompt(eval_db, eval_bell_circuit, prompt: str, expected_tokens: list[str]):
    try:
        res = run_agent_turn(
            eval_db,
            circuit_id=eval_bell_circuit.circuit_id,
            project_id=eval_bell_circuit.project_id,
            user_message=prompt,
            session_id="eval-session",
            app_settings=settings,
        )
    except GatewayUnavailableError as exc:
        pytest.fail(
            f"Live LLM call failed (provider={settings.llm_provider}, model={settings.llm_model}): "
            f"{exc.message} | detail={exc.detail}"
        )
    lower = res.response.lower()
    assert any(tok in lower for tok in expected_tokens), f"Prompt '{prompt}' got: {res.response}"
