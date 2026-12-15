"""#30 — Stateful Conversation Graph Bug Fix reference solution."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Single message stored inside conversation graph state."""

    role: str
    content: str
    msg_id: str | None = None


class InMemoryCheckpointer:
    """Thread-scoped persistence backend for multi-turn state graphs."""

    def __init__(self) -> None:
        self._store: dict[str, dict[str, Any]] = {}

    def get(self, thread_id: str) -> dict[str, Any] | None:
        """Load defensive snapshot copy for ``thread_id`` if present."""
        snap = self._store.get(thread_id)
        if snap is None:
            return None
        copied = dict(snap)
        if "messages" in copied:
            copied["messages"] = list(copied["messages"])
        return copied

    def put(self, thread_id: str, state: Mapping[str, Any]) -> None:
        """Persist defensive snapshot copy for ``thread_id``."""
        copied = dict(state)
        if "messages" in copied:
            copied["messages"] = list(copied["messages"])
        self._store[thread_id] = copied


def add_messages(
    existing: Sequence[ChatMessage],
    incoming: Sequence[ChatMessage],
) -> list[ChatMessage]:
    """Additive messages reducer preserving chronological history and idempotent msg_id."""
    merged = list(existing)
    index_by_id: dict[str, int] = {
        m.msg_id: idx for idx, m in enumerate(merged) if m.msg_id is not None
    }
    for msg in incoming:
        if msg.msg_id is not None and msg.msg_id in index_by_id:
            merged[index_by_id[msg.msg_id]] = msg
        else:
            if msg.msg_id is not None:
                index_by_id[msg.msg_id] = len(merged)
            merged.append(msg)
    return merged


class MemoryChatbotGraph:
    """Repaired stateful conversation graph with additive reducer + checkpointer persistence."""

    def __init__(self, checkpointer: InMemoryCheckpointer | None = None) -> None:
        self.checkpointer = checkpointer if checkpointer is not None else InMemoryCheckpointer()

    def _assistant_node(self, state: Mapping[str, Any]) -> dict[str, Any]:
        msgs: Sequence[ChatMessage] = state.get("messages", ())
        known_name = state.get("user_name")
        last_user = next((m.content for m in reversed(msgs) if m.role == "user"), "")

        name_match = re.search(
            r"(?:me llamo|soy|my name is)\s+([A-ZÁÉÍÓÚÑ][a-zA-ZÁÉÍÓÚÑ]+)",
            last_user,
            re.I,
        )
        extracted_name = name_match.group(1) if name_match else known_name

        if "¿cómo me llamo" in last_user.lower() or "what is my name" in last_user.lower():
            reply = f"Te llamas {extracted_name}." if extracted_name else "No lo sé todavía."
        elif extracted_name and name_match:
            reply = f"Hola {extracted_name}."
        else:
            reply = "Entendido."

        out: dict[str, Any] = {"messages": [ChatMessage("assistant", reply)]}
        if extracted_name:
            out["user_name"] = extracted_name
        return out

    def invoke(
        self,
        user_text: str,
        *,
        thread_id: str,
        msg_id: str | None = None,
    ) -> dict[str, Any]:
        """Run one conversational turn loading/updating checkpointed state for ``thread_id``."""
        if not isinstance(user_text, str) or not user_text.strip():
            raise ValueError("user_text must not be empty")
        if not isinstance(thread_id, str) or not thread_id.strip():
            raise ValueError("thread_id must not be empty")

        tid = thread_id.strip()
        prior = self.checkpointer.get(tid)
        state: dict[str, Any] = (
            prior if prior is not None else {"messages": [], "user_name": None}
        )

        user_msg = ChatMessage("user", user_text.strip(), msg_id=msg_id)
        state["messages"] = add_messages(state.get("messages", ()), [user_msg])

        delta = self._assistant_node(state)
        if "messages" in delta:
            state["messages"] = add_messages(state["messages"], delta["messages"])
        for key, val in delta.items():
            if key != "messages":
                state[key] = val

        self.checkpointer.put(tid, state)
        return state
