"""Unit tests for Phase 4 Layer A ConversationMemory."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.agent.memory import ConversationMemory, make_thread_id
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


def test_conversation_memory_persist_and_retrieve(db):
    mem = ConversationMemory(db, history_window=20)
    mem.add_user_message("p1", "c1", "What does my circuit do?")
    mem.add_tool_message(
        "p1",
        "c1",
        tool_name="inspect_circuit",
        tool_input={"circuit_id": "c1"},
        tool_output={"num_qubits": 2, "num_gates": 2},
        content="2 qubits, 2 gates",
    )
    mem.add_assistant_message("p1", "c1", "Your circuit prepares a Bell state.")

    history = mem.get_history("c1")
    assert len(history) == 3
    assert history[0].role == "user"
    assert history[0].content == "What does my circuit do?"
    assert history[1].role == "tool"
    assert history[1].tool_name == "inspect_circuit"
    assert history[1].tool_input == {"circuit_id": "c1"}
    assert history[1].tool_output == {"num_qubits": 2, "num_gates": 2}
    assert history[2].role == "assistant"
    assert history[2].thread_id == make_thread_id("c1")


def test_conversation_memory_thread_isolation(db):
    mem = ConversationMemory(db)
    mem.add_user_message("p1", "circuit-A", "Hello from A")
    mem.add_assistant_message("p1", "circuit-A", "Reply A")
    mem.add_user_message("p1", "circuit-B", "Hello from B")

    hist_a = mem.get_history("circuit-A")
    hist_b = mem.get_history("circuit-B")

    assert len(hist_a) == 2
    assert len(hist_b) == 1
    assert all(m.circuit_id == "circuit-A" for m in hist_a)
    assert hist_b[0].content == "Hello from B"


def test_conversation_memory_clear(db):
    mem = ConversationMemory(db)
    mem.add_user_message("p1", "c1", "Msg 1")
    mem.add_assistant_message("p1", "c1", "Msg 2")
    mem.add_user_message("p1", "c2", "Keep me")

    deleted = mem.clear_history("c1")
    assert deleted == 2
    assert mem.get_history("c1") == []
    assert len(mem.get_history("c2")) == 1


def test_to_langchain_messages_skips_tool_display_rows(db):
    mem = ConversationMemory(db)
    mem.add_user_message("p1", "c1", "Check state")
    mem.add_tool_message("p1", "c1", tool_name="get_quantum_state", content="summary")
    mem.add_assistant_message("p1", "c1", "State is |00⟩.")

    lc_msgs = mem.to_langchain_messages("c1")
    assert len(lc_msgs) == 2
    assert lc_msgs[0].type == "human"
    assert lc_msgs[1].type == "ai"
