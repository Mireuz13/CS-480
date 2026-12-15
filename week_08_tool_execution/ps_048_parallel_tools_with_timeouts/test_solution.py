"""Tests for #48 — Run Async Tools in Parallel with Isolated Timeouts."""

from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
import time
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_048_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolCallRequest = mod.ToolCallRequest
run_parallel_tool_calls = mod.run_parallel_tool_calls


async def test_parallel_batch_achieves_speedup_and_preserves_order() -> None:
    durations = {"c0": 0.08, "c1": 0.02, "c2": 0.06, "c3": 0.01}

    async def exec_fn(req: ToolCallRequest) -> str:
        await asyncio.sleep(durations[req.call_id])
        return f"done:{req.call_id}"

    calls = [ToolCallRequest(cid, "fetch", {}) for cid in ("c0", "c1", "c2", "c3")]
    t0 = time.monotonic()
    outcomes = await run_parallel_tool_calls(calls, exec_fn, timeout_s=0.5, max_concurrency=4)
    elapsed = time.monotonic() - t0

    assert [o.call_id for o in outcomes] == ["c0", "c1", "c2", "c3"]
    assert all(o.status == "ok" for o in outcomes)
    assert [o.output for o in outcomes] == ["done:c0", "done:c1", "done:c2", "done:c3"]
    assert elapsed < 0.16


async def test_isolates_timeout_and_exception_without_dropping_siblings() -> None:
    """Slide 5 sanity check: c1 times out, c3 raises RuntimeError, c0 and c2 stay intact."""

    async def exec_fn(req: ToolCallRequest) -> dict[str, object]:
        if req.call_id == "c0":
            await asyncio.sleep(0.03)
            return {"temp": 22}
        if req.call_id == "c1":
            await asyncio.sleep(0.50)
            return {"never": True}
        if req.call_id == "c2":
            await asyncio.sleep(0.005)
            return {"ok": True}
        raise RuntimeError("Downstream 500")

    calls = [ToolCallRequest(cid, "tool", {}) for cid in ("c0", "c1", "c2", "c3")]
    outcomes = await run_parallel_tool_calls(calls, exec_fn, timeout_s=0.08, max_concurrency=4)

    assert [o.call_id for o in outcomes] == ["c0", "c1", "c2", "c3"]
    assert outcomes[0].status == "ok" and outcomes[0].output == {"temp": 22}
    assert outcomes[1].status == "timeout"
    assert outcomes[2].status == "ok" and outcomes[2].output == {"ok": True}
    assert outcomes[3].status == "error" and "RuntimeError" in (outcomes[3].error or "")


async def test_enforces_max_concurrency_semaphore() -> None:
    active = 0
    peak = 0

    async def exec_fn(req: ToolCallRequest) -> int:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.02)
        active -= 1
        return 1

    calls = [ToolCallRequest(f"c{i}", "work") for i in range(6)]
    outcomes = await run_parallel_tool_calls(calls, exec_fn, timeout_s=0.5, max_concurrency=2)
    assert len(outcomes) == 6
    assert peak <= 2


async def test_empty_batch_and_invalid_args() -> None:
    async def noop(req: ToolCallRequest) -> None:
        return None

    assert await run_parallel_tool_calls([], noop) == []
    with pytest.raises(ValueError):
        await run_parallel_tool_calls([], noop, timeout_s=0.0)
    with pytest.raises(ValueError):
        await run_parallel_tool_calls([], noop, max_concurrency=0)
