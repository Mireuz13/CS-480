"""#30 — Stateful Conversation Graph Bug Fix (DEBUG EXERCISE)."""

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
        """Load snapshot for ``thread_id`` if present."""
        snap = self._store.get(thread_id)
        return dict(snap) if snap is not None else None

    def put(self, thread_id: str, state: Mapping[str, Any]) -> None:
        """Persist snapshot for ``thread_id``."""
        self._store[thread_id] = dict(state)


def add_messages(
    existing: Sequence[ChatMessage],
    incoming: Sequence[ChatMessage],
) -> list[ChatMessage]:
    """Additive messages reducer preserving chronological history and idempotent msg_id."""
    # BUG 1: Overwrites prior conversation instead of appending!
    _ = existing
    return list(incoming)


class MemoryChatbotGraph:
    """Conversational state graph with checkpointer (contains silent amnesia bugs in starter)."""

    def __init__(self, checkpointer: InMemoryCheckpointer | None = None) -> None:
        self.checkpointer = checkpointer if checkpointer is not None else InMemoryCheckpointer()

    def _assistant_node(self, state: Mapping[str, Any]) -> dict[str, Any]:
        msgs: Sequence[ChatMessage] = state.get("messages", ())
        known_name = state.get("user_name")
        last_user = next((m.content for m in reversed(msgs) if m.role == "user"), "")

        name_match = re.search(r"(?:me llamo|soy|my name is)\s+([A-ZÁÉÍÓÚÑ][a-zA-ZÁÉÍÓÚÑ]+)", last_user, re.I)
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
    ) -> dict[str, Any]:
        """Run one conversational turn preserving checkpointed state across calls."""
        if not user_text.strip() or not thread_id.strip():
            raise ValueError("user_text and thread_id must not be empty")

        # BUG 2: ignores checkpoint snapshot on load and discards state between turns!
        _ = self.checkpointer
        state: dict[str, Any] = {"messages": [ChatMessage("user", user_text.strip())], "user_name": None}
        delta = self._assistant_node(state)
        state["messages"] = add_messages(state["messages"], delta["messages"])
        if "user_name" in delta:
            state["user_name"] = delta["user_name"]
        return state
