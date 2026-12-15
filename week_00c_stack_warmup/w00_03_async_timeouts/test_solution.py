"""Suite determinista pytest para w00_03: Concurrencia Asíncrona con Timeouts Individuales.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
import time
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
TaskOutcome = mod.TaskOutcome
run_with_individual_timeouts = mod.run_with_individual_timeouts


async def test_five_tasks_succeed_and_preserve_input_order() -> None:
    delays = [0.04, 0.03, 0.02, 0.01, 0.005]
    completion_order: list[int] = []

    def make_task(idx: int, delay: float):
        async def _work() -> str:
            await asyncio.sleep(delay)
            completion_order.append(idx)
            return f"res-{idx}"

        return _work

    outcomes = await run_with_individual_timeouts(
        [make_task(i, d) for i, d in enumerate(delays)],
        timeout_seconds=0.5,
    )
    assert completion_order[0] == 4
    assert outcomes == [
        TaskOutcome(index=i, status="ok", value=f"res-{i}", error=None)
        for i in range(5)
    ]


async def test_individual_timeouts_do_not_abort_fast_tasks() -> None:
    async def fast(val: int) -> int:
        await asyncio.sleep(0.01)
        return val

    async def slow() -> int:
        await asyncio.sleep(0.4)
        return 999

    tasks = [
        lambda: fast(10),
        lambda: slow(),
        lambda: fast(20),
        lambda: slow(),
        lambda: fast(30),
    ]
    outcomes = await run_with_individual_timeouts(tasks, timeout_seconds=0.05)

    assert [o.status for o in outcomes] == ["ok", "timeout", "ok", "timeout", "ok"]
    assert [o.value for o in outcomes] == [10, None, 20, None, 30]
    assert outcomes[1].error is not None and "timeout" in outcomes[1].error.lower()
    assert outcomes[3].error is not None


async def test_execution_is_concurrent_and_non_blocking() -> None:
    async def slow(idx: int) -> int:
        await asyncio.sleep(0.35)
        return idx

    async def quick(idx: int) -> int:
        await asyncio.sleep(0.01)
        return idx

    tasks = [
        lambda: slow(0),
        lambda: slow(1),
        lambda: slow(2),
        lambda: quick(3),
        lambda: slow(4),
    ]
    start = time.perf_counter()
    outcomes = await run_with_individual_timeouts(tasks, timeout_seconds=0.06)
    elapsed = time.perf_counter() - start

    assert elapsed < 0.18
    assert [o.status for o in outcomes] == ["timeout", "timeout", "timeout", "ok", "timeout"]
    assert outcomes[3].value == 3


async def test_exceptions_are_isolated_per_task() -> None:
    async def ok_task() -> str:
        await asyncio.sleep(0.005)
        return "healthy"

    async def failing_async() -> str:
        await asyncio.sleep(0.005)
        raise RuntimeError("tool crashed")

    def failing_factory() -> asyncio.Future[str]:
        raise ValueError("bad factory config")

    async def timed_out() -> str:
        await asyncio.sleep(0.3)
        return "never"

    outcomes = await run_with_individual_timeouts(
        [ok_task, failing_async, failing_factory, timed_out, ok_task],
        timeout_seconds=0.05,
    )
    assert [o.status for o in outcomes] == ["ok", "error", "error", "timeout", "ok"]
    assert outcomes[1].error is not None and "RuntimeError" in outcomes[1].error
    assert outcomes[2].error is not None and "ValueError" in outcomes[2].error


async def test_supports_direct_coroutines_and_none_return_value() -> None:
    async def return_none() -> None:
        await asyncio.sleep(0.005)
        return None

    async def return_num(n: int) -> int | None:
        await asyncio.sleep(0.005)
        return n

    outcomes = await run_with_individual_timeouts(
        [return_none(), return_num(7)],
        timeout_seconds=0.2,
    )
    assert outcomes == [
        TaskOutcome(index=0, status="ok", value=None, error=None),
        TaskOutcome(index=1, status="ok", value=7, error=None),
    ]


async def test_empty_tasks_returns_empty_list() -> None:
    assert await run_with_individual_timeouts([], timeout_seconds=1.0) == []


@pytest.mark.parametrize("bad_timeout", [0.0, -0.5, float("nan"), True])
async def test_invalid_timeout_raises_value_error(bad_timeout: float) -> None:
    async def noop() -> int:
        return 1

    with pytest.raises(ValueError):
        await run_with_individual_timeouts([noop], timeout_seconds=bad_timeout)


async def test_external_cancellation_is_propagated() -> None:
    started = asyncio.Event()

    async def wait_forever() -> str:
        started.set()
        await asyncio.sleep(5.0)
        return "done"

    parent_task = asyncio.create_task(
        run_with_individual_timeouts([wait_forever], timeout_seconds=2.0)
    )
    started_waiter = asyncio.create_task(started.wait())
    done, _ = await asyncio.wait(
        [parent_task, started_waiter],
        return_when=asyncio.FIRST_COMPLETED,
    )
    if parent_task in done:
        started_waiter.cancel()
        await parent_task  # Propaga NotImplementedError si starter.py no está implementado aún
        pytest.fail("run_with_individual_timeouts returned before waiting for task")

    parent_task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await parent_task
