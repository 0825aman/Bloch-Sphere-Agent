"""
Layer A: Conversation Memory — SQLite persistence via repository layer.

Stores user messages, assistant responses, and tool activity records scoped
by `thread_id = f"circuit_{circuit_id}"`. Never stores raw circuit JSON or
authoritative quantum numbers (Layer B ContextAssembler is always the source
of truth for circuit & simulation state).
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import repositories as repo
from app.db.models import ConversationMessageModel


def make_thread_id(circuit_id: str) -> str:
    """Canonical thread identifier tying conversation & checkpoints to a circuit."""
    return f"circuit_{circuit_id}"


def _serialize_json(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, default=str)
    except TypeError:
        return json.dumps(str(value))


def _deserialize_json(raw: Optional[str]) -> Any:
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw


class StoredConversationMessage(BaseModel):
    """API-safe representation of a persisted conversation message."""

    id: str
    project_id: str
    circuit_id: str
    thread_id: str
    role: str
    content: Optional[str] = None
    tool_name: Optional[str] = None
    tool_input: Any = None
    tool_output: Any = None
    is_summary: bool = False
    created_at: datetime

    @classmethod
    def from_orm_model(cls, row: ConversationMessageModel) -> "StoredConversationMessage":
        return cls(
            id=row.id,
            project_id=row.project_id,
            circuit_id=row.circuit_id,
            thread_id=row.thread_id,
            role=row.role,
            content=row.content,
            tool_name=row.tool_name,
            tool_input=_deserialize_json(row.tool_input),
            tool_output=_deserialize_json(row.tool_output),
            is_summary=bool(row.is_summary),
            created_at=row.created_at,
        )


class ConversationMemory:
    """
    Manages Layer A conversation history backed by SQLite (`conversation_messages`).
    """

    def __init__(self, db: Session, history_window: int = 20) -> None:
        self._db = db
        self._history_window = history_window

    @staticmethod
    def thread_id_for(circuit_id: str) -> str:
        return make_thread_id(circuit_id)

    def add_user_message(
        self,
        project_id: str,
        circuit_id: str,
        content: str,
    ) -> StoredConversationMessage:
        row = repo.save_conversation_message(
            self._db,
            project_id=project_id,
            circuit_id=circuit_id,
            thread_id=make_thread_id(circuit_id),
            role="user",
            content=content,
        )
        return StoredConversationMessage.from_orm_model(row)

    def add_assistant_message(
        self,
        project_id: str,
        circuit_id: str,
        content: str,
        is_summary: bool = False,
    ) -> StoredConversationMessage:
        row = repo.save_conversation_message(
            self._db,
            project_id=project_id,
            circuit_id=circuit_id,
            thread_id=make_thread_id(circuit_id),
            role="assistant",
            content=content,
            is_summary=is_summary,
        )
        return StoredConversationMessage.from_orm_model(row)

    def add_tool_message(
        self,
        project_id: str,
        circuit_id: str,
        tool_name: str,
        tool_input: Any = None,
        tool_output: Any = None,
        content: Optional[str] = None,
    ) -> StoredConversationMessage:
        row = repo.save_conversation_message(
            self._db,
            project_id=project_id,
            circuit_id=circuit_id,
            thread_id=make_thread_id(circuit_id),
            role="tool",
            content=content,
            tool_name=tool_name,
            tool_input=_serialize_json(tool_input),
            tool_output=_serialize_json(tool_output),
        )
        return StoredConversationMessage.from_orm_model(row)

    def get_history(
        self,
        circuit_id: str,
        limit: Optional[int] = None,
    ) -> list[StoredConversationMessage]:
        effective_limit = limit if limit is not None else self._history_window
        rows = repo.get_conversation_messages(
            self._db,
            thread_id=make_thread_id(circuit_id),
            limit=effective_limit,
        )
        return [StoredConversationMessage.from_orm_model(r) for r in rows]

    def to_langchain_messages(
        self,
        circuit_id: str,
        limit: Optional[int] = None,
    ) -> list[BaseMessage]:
        """
        Convert stored history into LangChain HumanMessage / AIMessage pairs.

        Tool display records (`role == 'tool'`) are intentionally omitted from
        raw LLM message history because sending orphaned ToolMessages without a
        matching AIMessage tool_calls block is rejected by provider APIs (Groq,
        OpenAI-compatible). Layer B ContextAssembler always supplies live state.
        """
        messages: list[BaseMessage] = []
        for item in self.get_history(circuit_id, limit=limit):
            if item.role == "user" and item.content:
                messages.append(HumanMessage(content=item.content))
            elif item.role == "assistant" and item.content:
                prefix = "[Earlier conversation summary] " if item.is_summary else ""
                messages.append(AIMessage(content=f"{prefix}{item.content}"))
        return messages

    def count_messages(self, circuit_id: str) -> int:
        return repo.count_conversation_messages(self._db, make_thread_id(circuit_id))

    def clear_history(self, circuit_id: str) -> int:
        return repo.clear_conversation_messages(
            self._db,
            circuit_id=circuit_id,
            thread_id=make_thread_id(circuit_id),
        )
