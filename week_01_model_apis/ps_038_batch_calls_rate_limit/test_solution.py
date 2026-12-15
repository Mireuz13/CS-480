"""Suite determinista pytest para #38: Batch Calls Without Tripping the Rate Limit.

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
estimate_tokens = mod.estimate_tokens
DualRateLimiter = mod.DualRateLimiter
batch_calls_with_rate_limit = mod.batch_calls_with_rate_limit


class FakeClock:
    def __init__(self, initial: float = 0.0) -> None:
        self.now = initial
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds
        await asyncio.sleep(0)


def test_estimate_tokens_basic() -> None:
    assert estimate_tokens("") == 0
    assert estimate_tokens("a") == 1
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcde") == 2


async def test_preserves_input_order_when_earlier_items_finish_slower() -> None:
    clock = FakeClock()

    async def call_fn(prompt: str) -> str:
        delay = 0.012 if prompt == "p0" else 0.001
        await asyncio.sleep(delay)
        return f"reply:{prompt}"

    batch = await batch_calls_with_rate_limit(
        ["p0", "p1", "p2", "p3"],
        call_fn,
        max_concurrency=4,
        max_rpm=100,
        max_tpm=10_000,
        clock=clock,
        sleep_fn=clock.sleep,
    )

    assert batch.results == ["reply:p0", "reply:p1", "reply:p2", "reply:p3"]
    assert batch.metrics.total_calls == 4
    assert batch.metrics.throttled_waits == 0
    assert clock.sleeps == []


async def test_respects_max_concurrency_semaphore_and_records_max_in_flight() -> None:
    clock = FakeClock()
    active = 0
    observed_peak = 0

    async def call_fn(prompt: str) -> str:
        nonlocal active, observed_peak
        active += 1
        observed_peak = max(observed_peak, active)
        try:
            await asyncio.sleep(0.004)
            return prompt.upper()
        finally:
            active -= 1

    batch = await batch_calls_with_rate_limit(
        ["a", "b", "c", "d", "e", "f"],
        call_fn,
        max_concurrency=2,
        max_rpm=100,
        max_tpm=10_000,
        clock=clock,
        sleep_fn=clock.sleep,
    )

    assert observed_peak == 2
    assert batch.metrics.max_in_flight == 2
    assert batch.results == ["A", "B", "C", "D", "E", "F"]


async def test_rpm_throttling_with_virtual_clock() -> None:
    clock = FakeClock()
    call_times: list[float] = []

    async def call_fn(prompt: str) -> str:
        call_times.append(clock())
        await asyncio.sleep(0)
        return prompt

    batch = await batch_calls_with_rate_limit(
        ["p0", "p1", "p2", "p3", "p4"],
        call_fn,
        max_concurrency=3,
        max_rpm=2,
        max_tpm=100_000,
        window_seconds=60.0,
        token_estimator=lambda _: 10,
        clock=clock,
        sleep_fn=clock.sleep,
    )

    assert batch.results == ["p0", "p1", "p2", "p3", "p4"]
    assert batch.metrics.total_calls == 5
    assert batch.metrics.throttled_waits == 2
    assert clock.sleeps == pytest.approx([60.0, 60.0])
    assert call_times == pytest.approx([0.0, 0.0, 60.0, 60.0, 120.0])


async def test_tpm_throttling_waits_for_oldest_large_prompt_to_expire() -> None:
    clock = FakeClock()
    call_times: list[tuple[str, float]] = []
    token_map = {"big1": 25_000, "big2": 25_000, "small": 10_000}

    async def call_fn(prompt: str) -> str:
        call_times.append((prompt, clock()))
        await asyncio.sleep(0)
        return f"done:{prompt}"

    batch = await batch_calls_with_rate_limit(
        ["big1", "big2", "small"],
        call_fn,
        max_concurrency=3,
        max_rpm=60,
        max_tpm=40_000,
        window_seconds=60.0,
        token_estimator=lambda p: token_map[p],
        clock=clock,
        sleep_fn=clock.sleep,
    )

    assert batch.results == ["done:big1", "done:big2", "done:small"]
    assert batch.metrics.total_tokens == 60_000
    assert batch.metrics.throttled_waits == 1
    assert clock.sleeps == pytest.approx([60.0])
    # big1 sale en t=0 (25K); big2 espera a t=60 (cuando expira big1); small sale también en t=60 (25K+10K=35K <= 40K)
    assert call_times[0][1] == pytest.approx(0.0)
    assert call_times[1][1] == pytest.approx(60.0)
    assert call_times[2][1] == pytest.approx(60.0)


async def test_tpm_drops_multiple_small_entries_to_fit_next_large_item() -> None:
    clock = FakeClock()
    limiter = DualRateLimiter(
        max_rpm=10,
        max_tpm=100,
        window_seconds=10.0,
        clock=clock,
        sleep_fn=clock.sleep,
    )

    await limiter.acquire(30)  # t=0 -> 30
    clock.now = 2.0
    await limiter.acquire(30)  # t=2 -> 60
    clock.now = 4.0
    await limiter.acquire(30)  # t=4 -> 90 (queda 10)
    clock.now = 5.0
    # Para meter 50 tokens: liberar t=0 deja 60 usados (libre 40 < 50); hay que esperar a t=2+10=12.0 (7s)
    await limiter.acquire(50)

    assert clock.now == pytest.approx(12.0)
    assert clock.sleeps == pytest.approx([7.0])
    assert limiter.throttled_waits == 1


async def test_empty_batch_returns_zero_metrics() -> None:
    clock = FakeClock()

    async def never_called(prompt: str) -> str:
        raise AssertionError("Should not be called")

    batch = await batch_calls_with_rate_limit(
        [],
        never_called,
        max_concurrency=2,
        max_rpm=10,
        max_tpm=1000,
        clock=clock,
        sleep_fn=clock.sleep,
    )

    assert batch.results == []
    assert batch.metrics.total_calls == 0
    assert batch.metrics.max_in_flight == 0
    assert batch.metrics.throttled_waits == 0
    assert batch.metrics.total_tokens == 0


async def test_item_exceeding_max_tpm_fails_fast_without_deadlock_or_calls() -> None:
    clock = FakeClock()
    called = False

    async def call_fn(prompt: str) -> str:
        nonlocal called
        called = True
        return prompt

    with pytest.raises(ValueError, match="max_tpm"):
        await batch_calls_with_rate_limit(
            ["ok", "too-huge"],
            call_fn,
            max_concurrency=2,
            max_rpm=10,
            max_tpm=100,
            token_estimator=lambda p: 50 if p == "ok" else 101,
            clock=clock,
            sleep_fn=clock.sleep,
        )

    assert called is False


async def test_invalid_limits_raise_value_error() -> None:
    async def noop(p: str) -> str:
        return p

    with pytest.raises(ValueError):
        await batch_calls_with_rate_limit(["a"], noop, max_concurrency=0, max_rpm=1, max_tpm=10)
    with pytest.raises(ValueError):
        await batch_calls_with_rate_limit(["a"], noop, max_concurrency=1, max_rpm=0, max_tpm=10)
    with pytest.raises(ValueError):
        await batch_calls_with_rate_limit(["a"], noop, max_concurrency=1, max_rpm=1, max_tpm=0)
    with pytest.raises(ValueError):
        await batch_calls_with_rate_limit(
            ["a"], noop, max_concurrency=1, max_rpm=1, max_tpm=10, window_seconds=0.0
        )
