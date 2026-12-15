"""Tests for MP7 — Modular Observable & Fault-Tolerant Agent Harness."""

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
    module_name = f"mp07_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TransientToolError = mod.TransientToolError
PermanentToolError = mod.PermanentToolError
HarnessStepInput = mod.HarnessStepInput
CircuitBreaker = mod.CircuitBreaker
AgentHarness = mod.AgentHarness


def test_circuit_breaker_transitions_closed_open_half_open_and_recovers() -> None:
    now = 100.0
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout_s=5.0, clock=lambda: now)
    assert cb.state == "closed" and cb.allow_request() is True
    assert cb.record_failure() is False
    assert cb.record_failure() is True
    assert cb.state == "open" and cb.allow_request() is False

    now = 106.0
    assert cb.state == "half_open"
    assert cb.allow_request() is True
    assert cb.allow_request() is False  # only 1 half-open probe in flight
    cb.record_success()
    assert cb.state == "closed"


def test_half_open_probe_failure_reopens_breaker() -> None:
    now = 0.0
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout_s=2.0, clock=lambda: now)
    cb.record_failure()
    assert cb.state == "open"
    now = 3.0
    assert cb.allow_request() is True
    assert cb.record_failure() is True
    assert cb.state == "open"


async def test_retries_transient_error_but_never_retries_permanent_error() -> None:
    counts = {"flaky": 0, "perm": 0}

    async def runner(step: HarnessStepInput) -> str:
        counts[step.target_name] += 1
        if step.target_name == "flaky":
            if counts["flaky"] < 3:
                raise TransientToolError("503 temporarily unavailable")
            return "recovered"
        raise PermanentToolError("403 forbidden")

    harness = AgentHarness(timeout_s=0.5, max_retries=2, failure_threshold=5)
    report = await harness.execute_batch(
        [HarnessStepInput("s1", "flaky"), HarnessStepInput("s2", "perm")],
        runner,
    )
    assert report.total_ok == 1 and report.total_failed == 1
    assert report.outcomes[0].status == "ok" and report.outcomes[0].attempts == 3
    assert report.outcomes[1].status == "error" and report.outcomes[1].attempts == 1
    assert counts["perm"] == 1


async def test_harness_isolates_timeouts_preserves_order_and_telemetry_spans() -> None:
    async def runner(step: HarnessStepInput) -> str:
        if step.step_id == "slow":
            await asyncio.sleep(0.30)
            return "late"
        if step.step_id == "fast_a":
            await asyncio.sleep(0.05)
            return "A"
        await asyncio.sleep(0.005)
        return "B"

    harness = AgentHarness(timeout_s=0.09, max_concurrency=3, failure_threshold=5)
    t0 = time.monotonic()
    rep = await harness.execute_batch(
        [
            HarnessStepInput("fast_a", "svc_a"),
            HarnessStepInput("slow", "svc_slow"),
            HarnessStepInput("fast_b", "svc_b"),
        ],
        runner,
    )
    assert time.monotonic() - t0 < 0.20
    assert [o.step_id for o in rep.outcomes] == ["fast_a", "slow", "fast_b"]
    assert [o.status for o in rep.outcomes] == ["ok", "timeout", "ok"]
    assert len(rep.spans) == 3
    assert all(sp.latency_ms >= 0.0 for sp in rep.spans)


async def test_open_breaker_short_circuits_subsequent_batch_calls() -> None:
    calls = 0

    async def failing_runner(step: HarnessStepInput) -> str:
        nonlocal calls
        calls += 1
        raise PermanentToolError("down")

    now = 10.0
    harness = AgentHarness(failure_threshold=2, recovery_timeout_s=30.0, clock=lambda: now)
    rep1 = await harness.execute_batch(
        [HarnessStepInput("1", "erp"), HarnessStepInput("2", "erp")],
        failing_runner,
    )
    assert rep1.circuit_trips == 1
    assert calls == 2

    # Next batch immediately rejected without invoking runner!
    rep2 = await harness.execute_batch([HarnessStepInput("3", "erp")], failing_runner)
    assert rep2.outcomes[0].status == "circuit_open"
    assert calls == 2


async def test_enforces_max_concurrency_and_handles_empty_batch() -> None:
    active = 0
    peak = 0

    async def runner(step: HarnessStepInput) -> int:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.02)
        active -= 1
        return 1

    harness = AgentHarness(max_concurrency=2)
    empty = await harness.execute_batch([], runner)
    assert empty.total_ok == 0 and empty.spans == ()

    rep = await harness.execute_batch(
        [HarnessStepInput(f"s{i}", f"t{i}") for i in range(5)], runner
    )
    assert rep.total_ok == 5 and peak <= 2


def test_invalid_configs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        CircuitBreaker(failure_threshold=0)
    with pytest.raises(ValueError):
        CircuitBreaker(recovery_timeout_s=-1.0)
    with pytest.raises(ValueError):
        AgentHarness(timeout_s=0.0)
    with pytest.raises(ValueError):
        AgentHarness(max_concurrency=0)
    with pytest.raises(ValueError):
        AgentHarness(max_retries=-1)


async def test_exhausted_transient_retries_reports_error_and_exact_attempts() -> None:
    async def always_transient(step: HarnessStepInput) -> str:
        raise TransientToolError("429 rate limited")

    harness = AgentHarness(max_retries=2, failure_threshold=10)
    rep = await harness.execute_batch([HarnessStepInput("s1", "api")], always_transient)
    assert rep.total_failed == 1
    assert rep.outcomes[0].attempts == 3
    assert rep.outcomes[0].status == "error"
    assert "429" in (rep.outcomes[0].error or "")


async def test_per_target_breakers_isolate_failing_service_from_healthy_service() -> None:
    async def mixed(step: HarnessStepInput) -> str:
        if step.target_name == "broken_db":
            raise PermanentToolError("connection refused")
        return f"ok:{step.step_id}"

    harness = AgentHarness(failure_threshold=1, recovery_timeout_s=60.0)
    rep1 = await harness.execute_batch([HarnessStepInput("1", "broken_db")], mixed)
    assert rep1.circuit_trips == 1

    rep2 = await harness.execute_batch(
        [HarnessStepInput("2", "broken_db"), HarnessStepInput("3", "healthy_api")],
        mixed,
    )
    assert rep2.outcomes[0].status == "circuit_open"
    assert rep2.outcomes[1].status == "ok" and rep2.outcomes[1].output == "ok:3"


async def test_harness_auto_recovers_when_breaker_clock_passes_recovery_timeout() -> None:
    now = 0.0
    fail_mode = True

    async def svc(step: HarnessStepInput) -> str:
        if fail_mode:
            raise PermanentToolError("down")
        return "healed"

    harness = AgentHarness(failure_threshold=1, recovery_timeout_s=5.0, clock=lambda: now)
    await harness.execute_batch([HarnessStepInput("a", "svc")], svc)
    assert harness.get_breaker("svc").state == "open"

    now = 6.0
    fail_mode = False
    rep = await harness.execute_batch([HarnessStepInput("b", "svc")], svc)
    assert rep.total_ok == 1 and rep.outcomes[0].output == "healed"
    assert harness.get_breaker("svc").state == "closed"


def test_breaker_trips_only_once_upon_crossing_threshold() -> None:
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout_s=10.0)
    assert cb.record_failure() is False
    assert cb.record_failure() is True
    assert cb.record_failure() is False  # already open -> not a newly tripped transition


def test_get_breaker_returns_same_instance_per_target() -> None:
    harness = AgentHarness()
    b1 = harness.get_breaker("erp")
    b2 = harness.get_breaker("erp")
    b3 = harness.get_breaker("billing")
    assert b1 is b2
    assert b1 is not b3
