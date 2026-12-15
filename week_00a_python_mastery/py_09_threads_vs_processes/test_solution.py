"""Suite determinista pytest para py_09: Threads vs. Processes.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import math
import os
import sys
import threading
import time
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"week_00a_python_mastery.{here.name}.{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TaskResult = mod.TaskResult
compute_iterated_sha256 = mod.compute_iterated_sha256
run_io_bound_threads = mod.run_io_bound_threads
run_io_bound_async = mod.run_io_bound_async
run_cpu_bound_processes = mod.run_cpu_bound_processes


def test_compute_iterated_sha256_matches_direct_calculation() -> None:
    expected = hashlib.sha256(hashlib.sha256(b"cs480").digest()).hexdigest()
    assert compute_iterated_sha256((b"cs480", 2)) == expected

    with pytest.raises(ValueError):
        compute_iterated_sha256((b"cs480", 0))


def test_run_cpu_bound_processes_with_module_toplevel_function() -> None:
    tasks = [(b"alpha", 250), (b"beta", 50), (b"gamma", 100)]
    results = run_cpu_bound_processes(compute_iterated_sha256, tasks, max_workers=2)

    assert len(results) == 3
    for idx, (payload, rounds) in enumerate(tasks):
        res = results[idx]
        assert res.index == idx
        assert res.ok is True
        assert res.value == compute_iterated_sha256((payload, rounds))
        assert res.error_type is None


def test_run_cpu_bound_processes_with_stdlib_function_and_item_error() -> None:
    results = run_cpu_bound_processes(
        math.factorial,
        [5, -1, 4],
        max_workers=2,
        fallback_value=-99,
    )
    assert results[0] == TaskResult(index=0, ok=True, value=120)
    assert results[1].index == 1
    assert results[1].ok is False
    assert results[1].value == -99
    assert results[1].error_type == "ValueError"
    assert results[2] == TaskResult(index=2, ok=True, value=24)


def test_run_cpu_bound_processes_rejects_unpicklable_lambda_and_closure() -> None:
    with pytest.raises(TypeError, match="picklable"):
        run_cpu_bound_processes(lambda x: x + 1, [1, 2])

    factor = 3

    def nested_closure(x: int) -> int:
        return x * factor

    with pytest.raises(TypeError, match="picklable"):
        run_cpu_bound_processes(nested_closure, [1, 2])


def test_run_io_bound_threads_preserves_order_and_runs_concurrently() -> None:
    lock = threading.Lock()
    active = 0
    max_active = 0

    def io_step(spec: tuple[int, float]) -> int:
        nonlocal active, max_active
        val, delay = spec
        with lock:
            active += 1
            max_active = max(max_active, active)
        try:
            time.sleep(delay)
            return val * 2
        finally:
            with lock:
                active -= 1

    # Primer elemento tarda más que los siguientes para probar preservación de orden
    items = [(0, 0.02), (1, 0.002), (2, 0.01), (3, 0.001)]
    results = run_io_bound_threads(io_step, items, max_workers=3)

    assert max_active >= 2
    assert [r.value for r in results] == [0, 2, 4, 6]
    assert [r.index for r in results] == [0, 1, 2, 3]
    assert all(r.ok for r in results)


def test_run_io_bound_threads_captures_exception_with_fallback() -> None:
    def maybe_fail(x: int) -> str:
        if x == 2:
            raise RuntimeError("timeout on chunk 2")
        return f"ok-{x}"

    results = run_io_bound_threads(maybe_fail, [1, 2, 3], max_workers=2, fallback_value="fallback")
    assert results[0] == TaskResult(index=0, ok=True, value="ok-1")
    assert results[1] == TaskResult(
        index=1,
        ok=False,
        value="fallback",
        error_type="RuntimeError",
        error_message="timeout on chunk 2",
    )
    assert results[2] == TaskResult(index=2, ok=True, value="ok-3")


async def test_run_io_bound_async_respects_concurrency_and_captures_errors() -> None:
    active = 0
    max_active = 0

    async def async_io(idx: int) -> str:
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        try:
            await asyncio.sleep(0.01 if idx == 0 else 0.001)
            if idx == 1:
                raise ConnectionError("reset")
            return f"async-{idx}"
        finally:
            active -= 1

    results = await run_io_bound_async(async_io, [0, 1, 2, 3], max_concurrency=2, fallback_value="retry")
    assert max_active == 2
    assert results[0] == TaskResult(index=0, ok=True, value="async-0")
    assert results[1] == TaskResult(
        index=1,
        ok=False,
        value="retry",
        error_type="ConnectionError",
        error_message="reset",
    )
    assert results[2] == TaskResult(index=2, ok=True, value="async-2")
    assert results[3] == TaskResult(index=3, ok=True, value="async-3")


async def test_empty_inputs_and_invalid_worker_counts() -> None:
    assert run_io_bound_threads(lambda x: x, []) == []
    assert run_cpu_bound_processes(compute_iterated_sha256, []) == []
    assert await run_io_bound_async(lambda x: asyncio.sleep(0, result=x), []) == []

    with pytest.raises(ValueError):
        run_io_bound_threads(lambda x: x, [1], max_workers=0)

    with pytest.raises(ValueError):
        run_cpu_bound_processes(compute_iterated_sha256, [(b"a", 1)], max_workers=0)

    with pytest.raises(ValueError):
        await run_io_bound_async(lambda x: asyncio.sleep(0, result=x), [1], max_concurrency=0)
