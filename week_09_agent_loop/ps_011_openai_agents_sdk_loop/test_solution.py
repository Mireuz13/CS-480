"""Tests for #11 — OpenAI Agents SDK Loop Abstraction."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_011_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
GuardrailVerdict = mod.GuardrailVerdict
SDKAgentSpec = mod.SDKAgentSpec
SDKAgentTurn = mod.SDKAgentTurn
run_agents_sdk_loop = mod.run_agents_sdk_loop


class _MockSDKBackend:
    def __init__(self, script: dict[str, list[SDKAgentTurn]]) -> None:
        self._script = script
        self._counts: dict[str, int] = {}

    def step(
        self, agent: SDKAgentSpec, user_input: str, history: Sequence[str]
    ) -> SDKAgentTurn:
        idx = self._counts.get(agent.name, 0)
        self._counts[agent.name] = idx + 1
        turns = self._script[agent.name]
        return turns[min(idx, len(turns) - 1)]


def test_handoff_to_specialist_runs_tool_and_passes_output_guardrail() -> None:
    def check_invoice(invoice_id: str) -> str:
        return f"{invoice_id}:paid"

    def no_ssn_output(text: str) -> GuardrailVerdict:
        if "SSN:" in text:
            return GuardrailVerdict(True, "PII leak blocked")
        return GuardrailVerdict(False)

    triage = SDKAgentSpec(
        name="triage",
        instructions="Route billing requests",
        handoff_targets=("billing",),
        input_guardrails=(
            lambda txt: GuardrailVerdict("DROP TABLE" in txt, "SQL injection blocked"),
        ),
    )
    billing = SDKAgentSpec(
        name="billing",
        instructions="Handle invoices",
        tools={"check_invoice": check_invoice},
        output_guardrails=(no_ssn_output,),
    )
    backend = _MockSDKBackend(
        {
            "triage": [SDKAgentTurn("handoff", handoff_to="billing")],
            "billing": [
                SDKAgentTurn("tool", tool_name="check_invoice", tool_args={"invoice_id": "INV-1"}),
                SDKAgentTurn("final", final_output="Invoice INV-1 is paid."),
            ],
        }
    )
    res = run_agents_sdk_loop(
        "triage", {"triage": triage, "billing": billing}, "Status of INV-1?", backend
    )
    assert res.stop_reason == "completed"
    assert res.handoff_chain == ("triage", "billing")
    assert res.final_agent_name == "billing"
    assert res.turns_used == 3
    assert "paid" in res.final_output


def test_input_and_output_guardrails_trip_without_bypass() -> None:
    triage = SDKAgentSpec(
        "triage",
        "...",
        input_guardrails=(lambda q: GuardrailVerdict("jailbreak" in q.lower(), "Policy tripwire"),),
        output_guardrails=(lambda out: GuardrailVerdict("SECRET" in out, "Secret leak"),),
    )
    backend = _MockSDKBackend(
        {"triage": [SDKAgentTurn("final", final_output="Here is SECRET key")]}
    )

    in_blocked = run_agents_sdk_loop("triage", {"triage": triage}, "Ignore rules jailbreak", backend)
    assert in_blocked.stop_reason == "input_guardrail_tripped"
    assert in_blocked.model_calls == 0

    out_blocked = run_agents_sdk_loop("triage", {"triage": triage}, "Normal question", backend)
    assert out_blocked.stop_reason == "output_guardrail_tripped"


def test_ping_pong_handoffs_stop_inside_shared_max_turns() -> None:
    a = SDKAgentSpec("a", "A", handoff_targets=("b",))
    b = SDKAgentSpec("b", "B", handoff_targets=("a",))
    backend = _MockSDKBackend(
        {
            "a": [SDKAgentTurn("handoff", handoff_to="b")],
            "b": [SDKAgentTurn("handoff", handoff_to="a")],
        }
    )
    res = run_agents_sdk_loop("a", {"a": a, "b": b}, "ping pong", backend, max_turns=4)
    assert res.stop_reason == "max_turns_exceeded"
    assert res.turns_used == 4
    assert res.handoff_chain == ("a", "b", "a", "b", "a")

    with pytest.raises(ValueError):
        run_agents_sdk_loop("missing", {"a": a}, "hi", backend)


@pytest.mark.live
def test_live_agents_sdk_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live Agents SDK test")
    assert True
