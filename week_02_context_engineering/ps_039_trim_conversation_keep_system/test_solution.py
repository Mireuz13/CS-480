"""Suite determinista pytest para #39: Trim the Conversation, Keep the System Prompt."""
from __future__ import annotations

import copy
import importlib.util
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TrimResult = mod.TrimResult
estimate_message_tokens = mod.estimate_message_tokens
count_messages_tokens = mod.count_messages_tokens
group_atomic_turns = mod.group_atomic_turns
trim_conversation_with_report = mod.trim_conversation_with_report
trim_conversation = mod.trim_conversation


def _explicit_counter(msg: Mapping[str, Any]) -> int:
    """Contador exacto determinista basado en campo `_tokens` para pruebas de frontera."""
    return int(msg["_tokens"])


def test_keeps_entire_conversation_when_within_budget() -> None:
    messages = [
        {"role": "system", "content": "Eres un asistente útil.", "_tokens": 50},
        {"role": "user", "content": "Hola", "_tokens": 20},
        {"role": "assistant", "content": "¡Hola!", "_tokens": 20},
    ]
    report = trim_conversation_with_report(
        messages,
        max_tokens=100,
        token_counter=_explicit_counter,
    )
    assert isinstance(report, TrimResult)
    assert len(report.messages) == 3
    assert report.total_tokens == 90
    assert report.evicted_messages == 0
    assert report.evicted_groups == 0


def test_evicts_oldest_turns_while_pinning_system_prompt() -> None:
    messages = [
        {"role": "system", "content": "Reglas críticas del sistema.", "_tokens": 100},
        {"role": "user", "content": "Turno viejo 1", "_tokens": 80},
        {"role": "assistant", "content": "Respuesta vieja 1", "_tokens": 80},
        {"role": "user", "content": "Turno reciente 2", "_tokens": 60},
        {"role": "assistant", "content": "Respuesta reciente 2", "_tokens": 60},
    ]
    trimmed = trim_conversation(
        messages,
        max_tokens=230,
        token_counter=_explicit_counter,
    )
    assert [m["content"] for m in trimmed] == [
        "Reglas críticas del sistema.",
        "Turno reciente 2",
        "Respuesta reciente 2",
    ]
    assert count_messages_tokens(trimmed, token_counter=_explicit_counter) == 220


def test_never_splits_multi_tool_call_atomic_block_or_leaves_orphan_tool() -> None:
    messages = [
        {"role": "system", "content": "System", "_tokens": 100},
        {"role": "user", "content": "Busca precios", "_tokens": 50},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {"id": "tc_1", "type": "function", "function": {"name": "get_price"}},
                {"id": "tc_2", "type": "function", "function": {"name": "get_stock"}},
            ],
            "_tokens": 60,
        },
        {"role": "tool", "tool_call_id": "tc_1", "content": '{"price": 10}', "_tokens": 200},
        {"role": "tool", "tool_call_id": "tc_2", "content": '{"stock": 5}', "_tokens": 200},
        {"role": "assistant", "content": "Precio 10 y stock 5.", "_tokens": 50},
        {"role": "user", "content": "Gracias, ¿envío gratis?", "_tokens": 40},
    ]

    # Presupuesto 400: caben system(100) + assistant_final(50) + user2(40) = 190.
    # El bloque tool completo pesa 60+200+200 = 460 -> no cabe entero (190+460 > 400).
    # Debe expulsar TODO el bloque tool + user1, sin dejar tool(tc_2) ni assistant(tc) parcial.
    report = trim_conversation_with_report(
        messages,
        max_tokens=400,
        token_counter=_explicit_counter,
    )
    roles = [m["role"] for m in report.messages]
    assert roles == ["system", "assistant", "user"]
    assert "tool" not in roles
    assert all("tool_calls" not in m for m in report.messages)
    assert report.total_tokens == 190
    assert report.evicted_groups == 2


def test_preserves_complete_tool_block_when_it_fits_together() -> None:
    messages = [
        {"role": "system", "content": "System", "_tokens": 200},
        {"role": "user", "content": "Región eu-west-1", "_tokens": 150},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": "tc1"}, {"id": "tc2"}],
            "_tokens": 120,
        },
        {"role": "tool", "tool_call_id": "tc1", "content": "r1", "_tokens": 450},
        {"role": "tool", "tool_call_id": "tc2", "content": "r2", "_tokens": 450},
        {"role": "user", "content": "Confirma plan final", "_tokens": 250},
    ]
    # Ventana 2000, reserva salida 500 -> presupuesto neto = 1500.
    # Se expulsa solo `user(150)` -> quedan 1470 tokens <= 1500.
    report = trim_conversation_with_report(
        messages,
        max_tokens=2000,
        reserve_output_tokens=500,
        token_counter=_explicit_counter,
    )
    assert report.available_budget == 1500
    assert report.total_tokens == 1470
    assert [m["role"] for m in report.messages] == [
        "system",
        "assistant",
        "tool",
        "tool",
        "user",
    ]


def test_contiguous_recency_suffix_stops_at_first_oversized_older_group() -> None:
    messages = [
        {"role": "system", "content": "Sys", "_tokens": 50},
        {"role": "user", "content": "Turno 1 antiguo pequeño", "_tokens": 20},
        {"role": "user", "content": "Turno 2 gigante", "_tokens": 300},
        {"role": "user", "content": "Turno 3 reciente", "_tokens": 40},
    ]
    trimmed = trim_conversation(
        messages,
        max_tokens=150,
        token_counter=_explicit_counter,
    )
    # No debe saltar Turno 2 para rescatar Turno 1 rompiendo la contigüidad temporal.
    assert [m["content"] for m in trimmed] == ["Sys", "Turno 3 reciente"]


def test_sanitizes_orphan_tool_or_incomplete_tool_calls_in_dirty_input() -> None:
    dirty_messages = [
        {"role": "system", "content": "Sys", "_tokens": 20},
        {"role": "tool", "tool_call_id": "ghost", "content": "orphan", "_tokens": 20},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": "tc_a"}, {"id": "tc_b"}],
            "_tokens": 20,
        },
        {"role": "tool", "tool_call_id": "tc_a", "content": "falta tc_b", "_tokens": 20},
        {"role": "user", "content": "Pregunta válida", "_tokens": 20},
    ]
    pinned, groups = group_atomic_turns(dirty_messages)
    assert len(pinned) == 1
    assert len(groups) == 1
    assert groups[0][0]["content"] == "Pregunta válida"

    trimmed = trim_conversation(
        dirty_messages,
        max_tokens=200,
        token_counter=_explicit_counter,
    )
    assert [m["content"] for m in trimmed] == ["Sys", "Pregunta válida"]


def test_works_without_system_prompt_and_with_default_estimator() -> None:
    messages = [
        {"role": "user", "content": "Primer mensaje largo " * 15},
        {"role": "assistant", "content": "Respuesta larga " * 15},
        {"role": "user", "content": "Última pregunta corta"},
    ]
    est_last = estimate_message_tokens(messages[-1])
    trimmed = trim_conversation(messages, max_tokens=est_last + 5)
    assert trimmed == [{"role": "user", "content": "Última pregunta corta"}]


def test_does_not_mutate_input_messages_and_returns_deep_copies() -> None:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": "Sys", "_tokens": 10},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": "tc1", "function": {"arguments": "{}"}}],
            "_tokens": 10,
        },
        {"role": "tool", "tool_call_id": "tc1", "content": "ok", "_tokens": 10},
    ]
    snapshot = copy.deepcopy(messages)
    trimmed = trim_conversation(messages, max_tokens=100, token_counter=_explicit_counter)

    trimmed[1]["tool_calls"][0]["id"] = "MUTATED"
    assert messages == snapshot


def test_raises_when_system_prompt_exceeds_budget_or_invalid_limits() -> None:
    messages = [
        {"role": "system", "content": "Enorme system prompt", "_tokens": 300},
        {"role": "user", "content": "Hola", "_tokens": 10},
    ]
    with pytest.raises(ValueError, match="System prompt"):
        trim_conversation(messages, max_tokens=250, token_counter=_explicit_counter)

    with pytest.raises(ValueError):
        trim_conversation(messages, max_tokens=100, reserve_output_tokens=100)
    with pytest.raises(ValueError):
        trim_conversation(messages, max_tokens=0)
