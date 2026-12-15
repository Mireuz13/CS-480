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
    module_name = f"cs480_ps095_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
AgentWorkQueue = mod.AgentWorkQueue
run_worker_pool = mod.run_worker_pool


def test_lease_expiry_reclaims_task_and_moves_to_dlq_after_max_attempts() -> None:
    q = AgentWorkQueue(max_attempts=2)
    q.enqueue("t1", "payload1")
    t = q.lease("w1", now=10.0, visibility_timeout=5.0)
    assert t is not None and t.attempts == 1
    assert q.reclaim_expired(12.0) == []
    assert q.reclaim_expired(15.0) == ["t1"]
    assert q.pending_count() == 1

    t2 = q.lease("w2", now=16.0, visibility_timeout=5.0)
    assert t2 is not None and t2.attempts == 2
    assert q.nack("t1", "fatal error") == "dlq"
    assert [x.task_id for x in q.dead_letter] == ["t1"]


async def test_worker_pool_retries_transient_error_and_quarantines_poison_pill() -> None:
    q = AgentWorkQueue(max_attempts=3)
    q.enqueue("ok", "hello")
    q.enqueue("flaky", "glitch")
    q.enqueue("poison", "never")
    seen: dict[str, int] = {"flaky": 0}

    async def handler(task):
        await asyncio.sleep(0.002)
        if task.task_id == "poison":
            raise ValueError("corrupted payload")
        if task.task_id == "flaky":
            seen["flaky"] += 1
            if seen["flaky"] == 1:
                raise RuntimeError("transient 503")
        return f"done:{task.payload}"

    stats = await run_worker_pool(q, handler, num_workers=2)
    assert stats.completed_ids == ["flaky", "ok"]
    assert stats.dlq_ids == ["poison"]
    assert stats.results["flaky"] == "done:glitch"

    with pytest.raises(ValueError):
        AgentWorkQueue(max_attempts=0)
