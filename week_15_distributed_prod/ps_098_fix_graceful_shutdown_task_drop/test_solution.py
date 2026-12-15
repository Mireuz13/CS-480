from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from collections import deque
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps098_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
run_graceful_worker = mod.run_graceful_worker


async def test_normal_idle_completion_smoke() -> None:
    q = deque(["t1", "t2"])
    finished: list[str] = []

    async def work(tid: str) -> None:
        await asyncio.sleep(0.002)
        finished.append(tid)

    ev = asyncio.Event()
    audit = await run_graceful_worker(q, work, ev, drain_timeout_seconds=0.05)
    assert audit.completed_ids == ["t1", "t2"]
    assert audit.dropped_ids == []
    assert finished == ["t1", "t2"]


async def test_shutdown_drains_fast_inflight_task_without_drop() -> None:
    q = deque(["t_inflight", "t_unclaimed"])
    finished: list[str] = []
    ev = asyncio.Event()

    async def work(tid: str) -> None:
        await asyncio.sleep(0.025)
        finished.append(tid)

    async def trigger_sigterm() -> None:
        await asyncio.sleep(0.005)
        ev.set()

    trigger = asyncio.create_task(trigger_sigterm())
    audit = await run_graceful_worker(q, work, ev, drain_timeout_seconds=0.10)
    await trigger

    assert audit.dropped_ids == []
    assert audit.completed_ids == ["t_inflight"]
    assert finished == ["t_inflight"]
    # Unclaimed item stays safely in queue instead of starting during shutdown
    assert list(q) == ["t_unclaimed"]


async def test_slow_task_exceeding_drain_timeout_is_requeued_not_dropped() -> None:
    q = deque(["t_slow"])
    ev = asyncio.Event()

    async def slow_work(tid: str) -> None:
        await asyncio.sleep(0.5)

    async def trigger_sigterm() -> None:
        await asyncio.sleep(0.005)
        ev.set()

    trigger = asyncio.create_task(trigger_sigterm())
    audit = await run_graceful_worker(q, slow_work, ev, drain_timeout_seconds=0.02)
    await trigger

    assert audit.dropped_ids == []
    assert audit.requeued_ids == ["t_slow"]
    assert list(q) == ["t_slow"]
