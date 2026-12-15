from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps089_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
BudgetedTask = mod.BudgetedTask
run_budgeted_fanout = mod.run_budgeted_fanout


async def test_concurrent_reservation_never_exceeds_budget() -> None:
    tasks = [
        BudgetedTask("low", priority=1, estimated_tokens=400, payload="p_low"),
        BudgetedTask("high_1", priority=10, estimated_tokens=400, payload="p1"),
        BudgetedTask("high_2", priority=8, estimated_tokens=400, payload="p2"),
        BudgetedTask("mid", priority=5, estimated_tokens=400, payload="p3"),
    ]

    async def runner(task):
        await asyncio.sleep(0.01)
        return (f"done:{task.payload}", 400)

    outcome = await run_budgeted_fanout(tasks, runner, total_budget=1000, max_concurrency=4)
    assert outcome.total_tokens_spent == 800
    assert outcome.remaining_budget == 200
    assert outcome.executed_ids == ["high_1", "high_2"]
    assert outcome.skipped_ids == ["mid", "low"]


async def test_unused_reservation_refunded_for_later_batch() -> None:
    # Wave 1 reserves 400+400=800 with max_concurrency=2, leaving 200.
    # Each actually only spends 250, so total spent after Wave 1 is 500 -> leftover 500 fits Wave 2!
    tasks = [
        BudgetedTask("a", priority=10, estimated_tokens=400, payload="A"),
        BudgetedTask("b", priority=9, estimated_tokens=400, payload="B"),
        BudgetedTask("c", priority=8, estimated_tokens=400, payload="C"),
    ]

    async def thrifty_runner(task):
        await asyncio.sleep(0.01 if task.task_id in {"a", "b"} else 0.03)
        return (task.payload, 250)

    # Launch with concurrency 2 so c starts after a/b refund!
    outcome = await run_budgeted_fanout(tasks, thrifty_runner, total_budget=950, max_concurrency=2)
    assert outcome.executed_ids == ["a", "b", "c"]
    assert outcome.total_tokens_spent == 750
    assert outcome.skipped_ids == []


async def test_invalid_inputs() -> None:
    async def noop(task):
        return ("", 0)

    with pytest.raises(ValueError):
        await run_budgeted_fanout([], noop, total_budget=-1)
    with pytest.raises(ValueError):
        await run_budgeted_fanout([], noop, total_budget=100, max_concurrency=0)
