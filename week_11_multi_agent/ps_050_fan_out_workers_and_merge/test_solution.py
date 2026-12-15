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
    module_name = f"cs480_ps050_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
Subtask = mod.Subtask
WorkerFinding = mod.WorkerFinding
fan_out_and_merge = mod.fan_out_and_merge


async def test_bounded_concurrency_and_timing_independent_merge() -> None:
    active = 0
    max_active = 0

    class DelayedMockWorker:
        async def run(self, task: Subtask):
            nonlocal active, max_active
            active += 1
            max_active = max(max_active, active)
            try:
                # Reverse completion delay: index 0 takes longest!
                await asyncio.sleep(0.025 if task.index == 0 else 0.004)
                if task.index == 0:
                    return [WorkerFinding(task.task_id, "Cache uses Redis", 0.7, ("doc_a",))]
                if task.index == 1:
                    return [WorkerFinding(task.task_id, "  cache  uses redis ", 0.92, ("doc_b",))]
                return [WorkerFinding(task.task_id, "Auth rotates JWT keys hourly", 0.85, ("doc_c",))]
            finally:
                active -= 1

    tasks = [
        Subtask("t2", 2, "auth"),
        Subtask("t0", 0, "cache"),
        Subtask("t1", 1, "cache again"),
    ]
    res = await fan_out_and_merge(tasks, DelayedMockWorker(), max_concurrency=2)

    assert max_active <= 2
    assert res.tasks_completed == 3
    assert [f.claim for f in res.findings] == [
        "  cache  uses redis ",
        "Auth rotates JWT keys hourly",
    ]
    assert res.findings[0].confidence == pytest.approx(0.92)
    assert res.findings[0].sources == ("doc_a", "doc_b")
    assert res.unique_sources == ["doc_a", "doc_b", "doc_c"]


async def test_empty_and_validation() -> None:
    class Dummy:
        async def run(self, task):
            return []

    empty = await fan_out_and_merge([], Dummy(), max_concurrency=3)
    assert empty.findings == []
    assert empty.tasks_completed == 0

    with pytest.raises(ValueError):
        await fan_out_and_merge([], Dummy(), max_concurrency=0)


@pytest.mark.live
async def test_live_fanout_requires_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set for live async fan-out test")
