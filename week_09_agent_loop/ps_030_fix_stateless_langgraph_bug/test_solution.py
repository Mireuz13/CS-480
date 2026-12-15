"""Tests for #30 — Fix a Stateless LangGraph Bug."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_030_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ChatMessage = mod.ChatMessage
InMemoryCheckpointer = mod.InMemoryCheckpointer
MemoryChatbotGraph = mod.MemoryChatbotGraph
add_messages = mod.add_messages


def test_preserves_multi_turn_history_and_name_across_thread_id_matches_slide5() -> None:
    """Slide 5 sanity check: Turn 1 'Soy Ana' -> Turn 2 '¿Cómo me llamo?' recalls Ana across 4 messages."""
    ckpt = InMemoryCheckpointer()
    graph = MemoryChatbotGraph(checkpointer=ckpt)

    s1 = graph.invoke("Soy Ana", thread_id="sess-99")
    assert [m.role for m in s1["messages"]] == ["user", "assistant"]
    assert "Ana" in s1["messages"][-1].content

    s2 = graph.invoke("¿Cómo me llamo?", thread_id="sess-99")
    assert len(s2["messages"]) == 4
    assert [m.role for m in s2["messages"]] == ["user", "assistant", "user", "assistant"]
    assert "Ana" in s2["messages"][-1].content


def test_isolates_distinct_thread_ids_from_cross_session_leakage() -> None:
    ckpt = InMemoryCheckpointer()
    graph = MemoryChatbotGraph(checkpointer=ckpt)

    graph.invoke("Me llamo Carlos", thread_id="thread_alice")
    bob_state = graph.invoke("¿Cómo me llamo?", thread_id="thread_bob")
    assert "No lo sé" in bob_state["messages"][-1].content
    assert len(bob_state["messages"]) == 2


def test_add_messages_reducer_appends_and_deduplicates_by_msg_id() -> None:
    existing = [ChatMessage("user", "hi", msg_id="m1")]
    merged = add_messages(
        existing,
        [ChatMessage("user", "hi edited", msg_id="m1"), ChatMessage("assistant", "hello", msg_id="m2")],
    )
    assert len(merged) == 2
    assert merged[0].content == "hi edited"
    assert merged[1].content == "hello"

    with pytest.raises(ValueError):
        MemoryChatbotGraph().invoke("hi", thread_id="  ")
