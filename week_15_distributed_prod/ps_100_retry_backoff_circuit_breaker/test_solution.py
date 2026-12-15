from __future__ import annotations

import importlib.util
import os
import random
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps100_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TransientUpstreamError = mod.TransientUpstreamError
NonRetryableClientError = mod.NonRetryableClientError
CircuitOpenError = mod.CircuitOpenError
CircuitBreaker = mod.CircuitBreaker
execute_with_resilience = mod.execute_with_resilience


def test_retries_transient_with_capped_jittered_backoff_then_succeeds() -> None:
    breaker = CircuitBreaker(failure_threshold=5, recovery_timeout=10.0)
    sleeps: list[float] = []
    attempts = 0
    now = 0.0

    def op() -> str:
        nonlocal attempts
        attempts += 1
        if attempts <= 2:
            raise TransientUpstreamError("503 temporarily unavailable")
        return "ok-recovered"

    res = execute_with_resilience(
        op,
        breaker,
        max_retries=3,
        base_delay=0.2,
        max_delay=0.5,
        clock=lambda: now,
        sleep_fn=sleeps.append,
        rng=random.Random(1),
    )
    assert res == "ok-recovered"
    assert attempts == 3
    assert len(sleeps) == 2
    assert 0.0 <= sleeps[0] <= 0.2 and 0.0 <= sleeps[1] <= 0.4
    assert breaker.state == "closed"


def test_breaker_trips_open_fails_fast_and_recovers_after_timeout() -> None:
    breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=5.0, half_open_max_calls=1)
    now = 100.0
    upstream_calls = 0

    def always_down() -> str:
        nonlocal upstream_calls
        upstream_calls += 1
        raise TransientUpstreamError("503 down")

    with pytest.raises(TransientUpstreamError):
        execute_with_resilience(
            always_down,
            breaker,
            max_retries=3,
            clock=lambda: now,
            sleep_fn=lambda _: None,
        )
    # Tripped at failure #2 without wasting retry 3!
    assert breaker.state == "open"
    assert upstream_calls == 2

    # Immediate next call fails fast with ZERO upstream calls!
    with pytest.raises(CircuitOpenError):
        execute_with_resilience(
            always_down,
            breaker,
            max_retries=2,
            clock=lambda: now + 1.0,
            sleep_fn=lambda _: None,
        )
    assert upstream_calls == 2

    # Advance past recovery_timeout -> half-open probe succeeds -> closes cleanly!
    now = 106.0
    ok = execute_with_resilience(
        lambda: "healthy-again",
        breaker,
        max_retries=1,
        clock=lambda: now,
        sleep_fn=lambda _: None,
    )
    assert ok == "healthy-again"
    assert breaker.state == "closed"


def test_non_retryable_client_error_fails_immediately_without_tripping_breaker() -> None:
    breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=5.0)
    calls = 0

    def bad_auth() -> str:
        nonlocal calls
        calls += 1
        raise NonRetryableClientError("401 bad API key")

    with pytest.raises(NonRetryableClientError):
        execute_with_resilience(
            bad_auth,
            breaker,
            max_retries=4,
            clock=lambda: 0.0,
            sleep_fn=lambda _: None,
        )
    assert calls == 1
    assert breaker.state == "closed"
