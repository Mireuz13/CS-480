from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps092_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
WorkerSpec = mod.WorkerSpec
run_supervised_batch = mod.run_supervised_batch


async def test_healthy_batch_smoke() -> None:
    async def ok_worker(spec):
        return f"ok:{spec.payload}"

    report = await run_supervised_batch([WorkerSpec("w1", "a"), WorkerSpec("w2", "b")], ok_worker)
    assert report.overall_status == "complete"
    assert report.succeeded == {"w1": "ok:a", "w2": "ok:b"}
    assert report.failed == {}


async def test_single_worker_exception_does_not_discard_healthy_workers() -> None:
    async def mixed_worker(spec):
        if spec.worker_id == "w_bad":
            raise RuntimeError("boom in downstream API")
        await asyncio.sleep(0.005)
        return f"result:{spec.payload}"

    tasks = [WorkerSpec("w1", "p1"), WorkerSpec("w_bad", "p2"), WorkerSpec("w3", "p3")]
    report = await run_supervised_batch(tasks, mixed_worker, per_worker_timeout=0.05, max_retries=0)
    assert report.overall_status == "degraded"
    assert report.succeeded == {"w1": "result:p1", "w3": "result:p3"}
    assert "w_bad" in report.failed
    assert "RuntimeError" in report.failed["w_bad"]


async def test_transient_failure_recovers_with_retry_and_hangs_timeout_cleanly() -> None:
    calls: dict[str, int] = {"flaky": 0}

    async def worker(spec):
        if spec.worker_id == "flaky":
            calls["flaky"] += 1
            if calls["flaky"] == 1:
                raise ConnectionError("transient glitch")
            return "recovered"
        if spec.worker_id == "slow":
            await asyncio.sleep(0.2)
            return "too_late"
        return "fast_ok"

    tasks = [WorkerSpec("flaky", "1"), WorkerSpec("slow", "2"), WorkerSpec("fast", "3")]
    report = await run_supervised_batch(tasks, worker, per_worker_timeout=0.02, max_retries=1)
    assert report.overall_status == "degraded"
    assert report.succeeded == {"flaky": "recovered", "fast": "fast_ok"}
    assert report.attempts_by_worker["flaky"] == 2
    assert "TimeoutError" in report.failed["slow"]


async def test_all_failed_reports_failed_status() -> None:
    async def broken(spec):
        raise ValueError("dead")

    report = await run_supervised_batch([WorkerSpec("a", "x")], broken, max_retries=0)
    assert report.overall_status == "failed"
    assert report.succeeded == {}
    assert "a" in report.failed
