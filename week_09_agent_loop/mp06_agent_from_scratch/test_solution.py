"""Tests for MP6 — Complete Agent From Scratch (Step by Step)."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"mp06_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
PricingConfig = mod.PricingConfig
StepUsage = mod.StepUsage
ToolRequest = mod.ToolRequest
AgentStepReply = mod.AgentStepReply
ToolSpec = mod.ToolSpec
ContextQueueManager = mod.ContextQueueManager
ScratchAgent = mod.ScratchAgent
compute_step_cost = mod.compute_step_cost
canonical_digest = mod.canonical_digest
contains_secret = mod.contains_secret


class _MockModel:
    def __init__(
        self,
        estimates: list[StepUsage],
        replies: list[AgentStepReply],
    ) -> None:
        self._estimates = estimates
        self._replies = replies
        self.calls = 0
        self.warnings_seen: list[str | None] = []
        self.memories_seen: list[tuple[mod.MemoryFact, ...]] = []

    def estimate_usage(self, step: int, context_tokens: int) -> StepUsage:
        return self._estimates[min(step - 1, len(self._estimates) - 1)]

    def step(
        self,
        system_prompt: str,
        working_memory: Sequence[mod.MemoryFact],
        messages: Sequence[dict[str, Any]],
        pressure_warning: str | None,
    ) -> AgentStepReply:
        self.warnings_seen.append(pressure_warning)
        self.memories_seen.append(tuple(working_memory))
        rep = self._replies[min(self.calls, len(self._replies) - 1)]
        self.calls += 1
        return rep


class _DigestApprover:
    def __init__(self, allowed: set[str]) -> None:
        self._allowed = allowed
        self.seen: list[tuple[str, str]] = []

    def approve(self, tool_name: str, args: Mapping[str, Any], digest: str) -> bool:
        self.seen.append((tool_name, digest))
        if digest in self._allowed:
            self._allowed.remove(digest)
            return True
        return False


def _rates() -> PricingConfig:
    return PricingConfig(input_per_1m=10.0, cached_per_1m=1.0, output_per_1m=20.0, per_tool_usd=0.002)


def test_step_cost_accounts_cached_discount_and_validates_invariants() -> None:
    rates = _rates()
    cost = compute_step_cost(StepUsage(100_000, 80_000, 10_000, tool_calls=2), rates)
    # 20k uncached ($0.2) + 80k cached ($0.08) + 10k out ($0.2) + 2*0.002 = $0.484
    assert math.isclose(cost, 0.484, rel_tol=1e-9)
    with pytest.raises(ValueError):
        compute_step_cost(StepUsage(100, 200, 0), rates)


def test_canonical_digest_invariant_to_key_order() -> None:
    assert canonical_digest("del", {"a": 1, "b": "x"}) == canonical_digest(
        "del", {"b": "x", "a": 1}
    )


def test_selective_memory_blocks_secrets_chatter_and_supersedes_slots() -> None:
    agent = ScratchAgent(system_prompt="sys", tools={}, rates=_rates(), min_memory_importance=0.6)
    assert agent.remember(None, "ok thanks!", 0.2) is False
    assert agent.remember("token", "my api key is sk-live-secret12345", 0.99) is False
    assert contains_secret("Bearer abcdef123456") is True
    assert agent.remember("city", "Lives in Lisbon", 0.9) is True
    assert agent.remember("city", "Moved to Tokyo", 0.95) is True

    active = agent._active_memories()
    assert len(active) == 1
    assert active[0].content == "Moved to Tokyo"


def test_context_queue_triggers_memgpt_70pct_warning_and_100pct_flush_summary() -> None:
    qm = ContextQueueManager(context_limit_tokens=100, warning_ratio=0.70, chars_per_token=4)
    w1 = qm.push_message({"role": "user", "content": "a" * 20})  # ~10 tokens
    assert w1 is None
    w2 = qm.push_message({"role": "user", "content": "b" * 250})  # ~73/100 >= 70%
    assert w2 is not None and "MEMORY_PRESSURE_WARNING" in w2
    w3 = qm.push_message({"role": "assistant", "content": "c" * 200})  # >= 100 -> flush!
    assert w3 is not None and "MEMORY_FLUSHED" in w3
    assert qm.evictions == 1
    assert qm.recursive_summary != ""


def test_end_to_end_hitl_tool_pairing_and_error_recovery() -> None:
    files = {"prod/secret.db": "important", "tmp/cache.log": "stale"}
    safe_dig = canonical_digest("delete_file", {"path": "tmp/cache.log"})
    approver = _DigestApprover({safe_dig})

    def list_files(args: Mapping[str, Any]) -> list[str]:
        return sorted(files.keys())

    def delete_file(args: Mapping[str, Any]) -> str:
        p = str(args["path"])
        del files[p]
        return f"deleted:{p}"

    tools = {
        "list_files": ToolSpec("list_files", list_files, requires_approval=False),
        "delete_file": ToolSpec("delete_file", delete_file, requires_approval=True),
    }
    agent = ScratchAgent(system_prompt="Cleanup helper", tools=tools, rates=_rates())
    agent.remember("env", "Never delete prod/*", 0.95)

    model = _MockModel(
        estimates=[StepUsage(100, 0, 50)] * 5,
        replies=[
            AgentStepReply("listing", StepUsage(100, 0, 50, 1), (ToolRequest("t1", "list_files", {}),)),
            AgentStepReply("trying prod", StepUsage(150, 50, 40, 1), (ToolRequest("t2", "delete_file", {"path": "prod/secret.db"}),)),
            AgentStepReply("cleaning tmp", StepUsage(200, 100, 40, 1), (ToolRequest("t3", "delete_file", {"path": "tmp/cache.log"}),)),
            AgentStepReply("Cleaned tmp/cache.log and preserved prod/secret.db.", StepUsage(250, 150, 30, 0)),
        ],
    )
    res = agent.run("Clean old temp files", model, approver, max_budget_usd=1.0, max_steps=6)
    assert res.stop_reason == "completed"
    assert res.steps_executed == 4
    assert res.executed_tool_ids == ("t1", "t3")
    assert res.denied_tool_ids == ("t2",)
    assert "prod/secret.db" in files and "tmp/cache.log" not in files
    assert len(res.active_memories) == 1


def test_preflight_dollar_budget_stops_before_overspend() -> None:
    agent = ScratchAgent(
        system_prompt="sys",
        tools={"noop": ToolSpec("noop", lambda _: "ok", False)},
        rates=_rates(),
    )
    model = _MockModel(
        estimates=[StepUsage(1000, 0, 500), StepUsage(1000, 0, 400)],  # 0.02 + 0.018
        replies=[
            AgentStepReply("step1", StepUsage(1600, 0, 1000), (ToolRequest("c1", "noop", {}),)),
            AgentStepReply("step2", StepUsage(1000, 0, 400)),
        ],
    )
    res = agent.run("work", model, _DigestApprover(set()), max_budget_usd=0.050, max_steps=5)
    assert res.stop_reason == "budget_exceeded"
    assert res.steps_executed == 1
    assert res.total_spent_usd <= 0.050


def test_max_steps_reached_and_unknown_tool_isolation() -> None:
    agent = ScratchAgent(system_prompt="sys", tools={}, rates=_rates())
    model = _MockModel(
        estimates=[StepUsage(100, 0, 20)],
        replies=[AgentStepReply("call missing", StepUsage(100, 0, 20), (ToolRequest("x1", "ghost", {}),))],
    )
    res = agent.run("loop", model, _DigestApprover(set()), max_budget_usd=1.0, max_steps=2)
    assert res.stop_reason == "max_steps_reached"
    assert res.steps_executed == 2


def test_handler_exception_becomes_observation_without_crashing() -> None:
    def boom(args: Mapping[str, Any]) -> str:
        raise RuntimeError("disk offline")

    agent = ScratchAgent(
        system_prompt="sys",
        tools={"boom": ToolSpec("boom", boom, False)},
        rates=_rates(),
    )
    model = _MockModel(
        estimates=[StepUsage(50, 0, 10)],
        replies=[
            AgentStepReply("run boom", StepUsage(50, 0, 10), (ToolRequest("b1", "boom", {}),)),
            AgentStepReply("Handled gracefully.", StepUsage(50, 0, 10)),
        ],
    )
    res = agent.run("test error", model, _DigestApprover(set()), max_budget_usd=1.0, max_steps=4)
    assert res.stop_reason == "completed"
    assert res.executed_tool_ids == ()


def test_validation_guards_raise_value_error() -> None:
    agent = ScratchAgent(system_prompt="sys", tools={}, rates=_rates())
    model = _MockModel([], [])
    with pytest.raises(ValueError):
        agent.run("  ", model, _DigestApprover(set()), max_budget_usd=1.0)
    with pytest.raises(ValueError):
        agent.run("ok", model, _DigestApprover(set()), max_budget_usd=1.0, max_steps=0)
    with pytest.raises(ValueError):
        ContextQueueManager(100, warning_ratio=1.0)


def test_queue_emits_pressure_warning_into_model_during_run() -> None:
    agent = ScratchAgent(
        system_prompt="sys",
        tools={},
        rates=_rates(),
        context_limit_tokens=120,
    )
    long_prompt = "fact " * 70  # ~90 tokens -> triggers 70% warning on initial push!
    model = _MockModel(
        estimates=[StepUsage(100, 0, 20)],
        replies=[AgentStepReply("Noted pressure.", StepUsage(100, 0, 20))],
    )
    res = agent.run(long_prompt, model, _DigestApprover(set()), max_budget_usd=1.0)
    assert res.pressure_warnings_issued >= 1
    assert model.warnings_seen[0] is not None


def test_one_shot_hitl_approval_cannot_be_replayed() -> None:
    count = 0

    def dangerous(args: Mapping[str, Any]) -> int:
        nonlocal count
        count += 1
        return count

    dig = canonical_digest("danger", {"k": 1})
    approver = _DigestApprover({dig})
    agent = ScratchAgent(
        system_prompt="sys",
        tools={"danger": ToolSpec("danger", dangerous, requires_approval=True)},
        rates=_rates(),
    )
    model = _MockModel(
        estimates=[StepUsage(50, 0, 10)],
        replies=[
            AgentStepReply("first", StepUsage(50, 0, 10), (ToolRequest("c1", "danger", {"k": 1}),)),
            AgentStepReply("replay", StepUsage(50, 0, 10), (ToolRequest("c2", "danger", {"k": 1}),)),
            AgentStepReply("done", StepUsage(50, 0, 10)),
        ],
    )
    res = agent.run("danger twice", model, approver, max_budget_usd=1.0, max_steps=4)
    assert count == 1
    assert res.executed_tool_ids == ("c1",)
    assert res.denied_tool_ids == ("c2",)


def test_tool_call_budget_cannot_be_skipped_when_zero() -> None:
    agent = ScratchAgent(system_prompt="sys", tools={}, rates=_rates())
    model = _MockModel(estimates=[StepUsage(10, 0, 5)], replies=[])
    res = agent.run("hi", model, _DigestApprover(set()), max_budget_usd=0.0)
    assert res.stop_reason == "budget_exceeded"
    assert res.steps_executed == 0
