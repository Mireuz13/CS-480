"""Suite determinista pytest para py_08: Primitivas asyncio.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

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
gather_with_concurrency_limit = mod.gather_with_concurrency_limit
run_producer_consumer = mod.run_producer_consumer
run_cancellable_task = mod.run_cancellable_task
run_with_timeout = mod.run_with_timeout


async def test_gather_respects_max_concurrency_and_preserves_order() -> None:
    active = 0
    max_observed = 0
    delays = [0.015, 0.002, 0.010, 0.001, 0.012, 0.003]

    def make_task(idx: int, delay: float):
        async def _task() -> tuple[int, str]:
            nonlocal active, max_observed
            active += 1
            max_observed = max(max_observed, active)
            try:
                await asyncio.sleep(delay)
                return idx, f"res-{idx}"
            finally:
                active -= 1

        return _task

    tasks = [make_task(i, d) for i, d in enumerate(delays)]
    results = await gather_with_concurrency_limit(tasks, max_concurrency=2)

    assert max_observed == 2
    assert results == [(i, f"res-{i}") for i in range(len(delays))]


async def test_gather_handles_empty_and_invalid_concurrency() -> None:
    assert await gather_with_concurrency_limit([], max_concurrency=3) == []
    with pytest.raises(ValueError):
        await gather_with_concurrency_limit([], max_concurrency=0)


async def test_gather_propagates_taskgroup_exception_group() -> None:
    cancelled_siblings: list[int] = []

    async def failing_task() -> int:
        await asyncio.sleep(0.002)
        raise RuntimeError("boom")

    async def slow_sibling() -> int:
        try:
            await asyncio.sleep(0.2)
            return 1
        except asyncio.CancelledError:
            cancelled_siblings.append(1)
            raise

    with pytest.raises(ExceptionGroup) as exc_info:
        await gather_with_concurrency_limit([slow_sibling, failing_task], max_concurrency=2)

    assert any(isinstance(e, RuntimeError) for e in exc_info.value.exceptions)
    assert cancelled_siblings == [1]


async def test_producer_consumer_preserves_order_and_uses_multiple_workers() -> None:
    active = 0
    max_active = 0

    async def process(val: int) -> int:
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        try:
            await asyncio.sleep(0.006 if val % 2 == 0 else 0.001)
            return val * 10
        finally:
            active -= 1

    results = await run_producer_consumer(
        range(6),
        process,
        num_workers=3,
        max_queue_size=2,
    )
    assert max_active >= 2
    assert max_active <= 3
    assert results == [0, 10, 20, 30, 40, 50]


async def test_producer_consumer_empty_input_and_validation() -> None:
    async def noop(x: int) -> int:
        return x

    assert await run_producer_consumer([], noop, num_workers=3) == []

    with pytest.raises(ValueError):
        await run_producer_consumer([1], noop, num_workers=0)

    with pytest.raises(ValueError):
        await run_producer_consumer([1], noop, max_queue_size=-1)


async def test_producer_consumer_backpressure_error_does_not_deadlock() -> None:
    async def flaky(x: int) -> int:
        await asyncio.sleep(0)
        if x == 1:
            raise ValueError("bad item")
        return x

    with pytest.raises(ExceptionGroup) as exc_info:
        await run_producer_consumer(
            range(20),
            flaky,
            num_workers=2,
            max_queue_size=1,
        )
    assert any(isinstance(e, ValueError) for e in exc_info.value.exceptions)


async def test_cancellable_task_runs_async_cleanup_and_reraises_cancelled_error() -> None:
    events: list[str] = []
    started = asyncio.Event()

    async def work() -> str:
        started.set()
        await asyncio.sleep(1.0)
        return "unreachable"

    async def on_cancel() -> None:
        await asyncio.sleep(0)
        events.append("cancelled_cleanup")

    def on_finally() -> None:
        events.append("finally_cleanup")

    task = asyncio.create_task(run_cancellable_task(work, on_cancel, on_finally=on_finally))
    started_waiter = asyncio.create_task(started.wait())
    await asyncio.wait({task, started_waiter}, return_when=asyncio.FIRST_COMPLETED)
    if task.done():
        started_waiter.cancel()
        await asyncio.gather(started_waiter, return_exceptions=True)
        await task
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert events == ["cancelled_cleanup", "finally_cleanup"]


async def test_cancellable_task_success_skips_on_cancel_but_runs_finally() -> None:
    events: list[str] = []

    async def work() -> str:
        await asyncio.sleep(0)
        return "done"

    def on_cancel() -> None:
        events.append("should_not_run")

    async def on_finally() -> None:
        await asyncio.sleep(0)
        events.append("finally")

    res = await run_cancellable_task(work, on_cancel, on_finally=on_finally)
    assert res == "done"
    assert events == ["finally"]


async def test_run_with_timeout_raises_timeout_error_after_cleanup() -> None:
    cleaned: list[bool] = []

    async def slow_work() -> str:
        await asyncio.sleep(0.5)
        return "late"

    def on_cancel() -> None:
        cleaned.append(True)

    with pytest.raises(TimeoutError):
        await run_with_timeout(slow_work, timeout_seconds=0.005, on_cancel=on_cancel)

    assert cleaned == [True]

    with pytest.raises(ValueError):
        await run_with_timeout(slow_work, timeout_seconds=0.0)
