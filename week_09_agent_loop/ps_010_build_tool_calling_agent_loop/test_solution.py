"""Tests for #10 — Native Tool-Calling Agent Loop."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_010_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolCallSpec = mod.ToolCallSpec
ModelTurn = mod.ModelTurn
run_tool_calling_agent = mod.run_tool_calling_agent


class _ScriptedModel:
    def __init__(self, turns: list[ModelTurn]) -> None:
        self._turns = turns
        self.calls = 0
        self.last_transcript: Sequence[mod.ConversationMessage] = ()

    def generate(self, messages: Sequence[mod.ConversationMessage]) -> ModelTurn:
        self.last_transcript = messages
        idx = min(self.calls, len(self._turns) - 1)
        self.calls += 1
        return self._turns[idx]


def test_multi_tool_and_error_recovery_preserves_call_id_pairing() -> None:
    def add(a: int, b: int) -> int:
        return a + b

    def get_rate(currency: str) -> float:
        if currency == "BAD":
            raise LookupError("Unknown currency BAD")
        return 1.25

    model = _ScriptedModel(
        [
            ModelTurn(
                "",
                tool_calls=(
                    ToolCallSpec("tc_1", "add", '{"a": 10, "b": 5}'),
                    ToolCallSpec("tc_2", "missing_fn", "{}"),
                    ToolCallSpec("tc_3", "get_rate", '{"currency": "BAD"}'),
                ),
            ),
            ModelTurn("", tool_calls=(ToolCallSpec("tc_4", "get_rate", '{"currency": "EUR"}'),)),
            ModelTurn("Total is 15 at EUR rate 1.25."),
        ]
    )
    out = run_tool_calling_agent(
        "Compute rate",
        model,
        {"add": add, "get_rate": get_rate},
        system_prompt="You are precise.",
        max_steps=5,
    )
    assert out.terminated_reason == "completed"
    assert out.steps_taken == 3
    assert out.tool_calls_executed == 4
    assert "1.25" in out.final_answer

    tool_msgs = [m for m in out.messages if m.role == "tool"]
    assert [m.tool_call_id for m in tool_msgs] == ["tc_1", "tc_2", "tc_3", "tc_4"]
    assert json.loads(tool_msgs[0].content) == {"ok": True, "output": 15}
    assert json.loads(tool_msgs[1].content)["error_code"] == "unknown_tool"
    assert json.loads(tool_msgs[2].content)["error_code"] == "tool_execution_error"


def test_stops_cleanly_on_max_steps_reached() -> None:
    model = _ScriptedModel([ModelTurn("", tool_calls=(ToolCallSpec("c1", "ping", "{}"),))])
    out = run_tool_calling_agent("loop", model, {"ping": lambda: "pong"}, max_steps=2)
    assert out.terminated_reason == "max_steps_reached"
    assert out.steps_taken == 2
    assert out.tool_calls_executed == 2


def test_invalid_inputs_raise_value_error() -> None:
    model = _ScriptedModel([])
    with pytest.raises(ValueError):
        run_tool_calling_agent("  ", model, {})
    with pytest.raises(ValueError):
        run_tool_calling_agent("ok", model, {}, max_steps=0)
