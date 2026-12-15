"""Suite determinista pytest para #03: Retry a Failed Model Call.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import random
import sys
from datetime import UTC, datetime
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
TransientModelError = mod.TransientModelError
PermanentModelError = mod.PermanentModelError
parse_retry_after = mod.parse_retry_after
classify_status_error = mod.classify_status_error
is_retryable_error = mod.is_retryable_error
compute_backoff_delay = mod.compute_backoff_delay
retry_model_call = mod.retry_model_call
async_retry_model_call = mod.async_retry_model_call


def test_classify_status_codes_transient_vs_permanent() -> None:
    for code in (429, 500, 502, 503, 504):
        err = classify_status_error(code, retry_after="3.5")
        assert isinstance(err, TransientModelError)
        assert err.status_code == code
        if code == 429:
            assert err.retry_after == 3.5

    for code in (400, 401, 403, 404):
        err = classify_status_error(code)
        assert isinstance(err, PermanentModelError)
        assert err.status_code == code

    assert is_retryable_error(TimeoutError("timed out")) == (True, None)
    assert is_retryable_error(ValueError("bad input")) == (False, None)


def test_parse_retry_after_numeric_http_date_and_invalid() -> None:
    assert parse_retry_after(5) == 5.0
    assert parse_retry_after("2.25") == 2.25
    assert parse_retry_after(-4.0) is None
    assert parse_retry_after("0") is None
    assert parse_retry_after("not-a-date") is None

    now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    assert parse_retry_after("Thu, 01 Jan 2026 12:00:07 GMT", now=now) == 7.0
    assert parse_retry_after("Thu, 01 Jan 2026 11:59:55 GMT", now=now) is None


def test_compute_backoff_delay_full_jitter_and_retry_after_floor() -> None:
    rng_a = random.Random(42)
    rng_b = random.Random(42)
    d0 = compute_backoff_delay(0, base_delay=1.0, max_delay=10.0, rng=rng_a)
    expected_d0 = rng_b.uniform(0.0, 1.0)
    assert d0 == pytest.approx(expected_d0)

    d3 = compute_backoff_delay(3, base_delay=2.0, max_delay=10.0, rng=rng_a)
    expected_d3 = rng_b.uniform(0.0, 10.0)
    assert d3 == pytest.approx(expected_d3)

    # Retry-After > jitter_delay debe imponerse como piso mínimo
    forced = compute_backoff_delay(0, base_delay=1.0, max_delay=10.0, retry_after=5.5, rng=random.Random(42))
    assert forced == 5.5


def test_retry_model_call_recovers_after_transient_errors_and_respects_retry_after() -> None:
    attempts = 0
    sleeps: list[float] = []

    def flaky_call() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise TransientModelError(429, retry_after=4.5)
        if attempts == 2:
            raise TransientModelError(503)
        return "ok-recovered"

    rng_ref = random.Random(7)
    rng_test = random.Random(7)
    expected_first = max(rng_ref.uniform(0.0, 1.0), 4.5)
    expected_second = rng_ref.uniform(0.0, 2.0)

    result = retry_model_call(
        flaky_call,
        max_retries=3,
        base_delay=1.0,
        max_delay=16.0,
        sleep_fn=sleeps.append,
        rng=rng_test,
    )

    assert result == "ok-recovered"
    assert attempts == 3
    assert sleeps == pytest.approx([expected_first, expected_second])


@pytest.mark.parametrize("status_code", [400, 401, 403, 404])
def test_permanent_error_aborts_immediately_without_sleeping(status_code: int) -> None:
    attempts = 0
    sleeps: list[float] = []

    def fail_fast() -> str:
        nonlocal attempts
        attempts += 1
        raise PermanentModelError(status_code)

    with pytest.raises(PermanentModelError) as exc_info:
        retry_model_call(fail_fast, max_retries=5, sleep_fn=sleeps.append, rng=random.Random(1))

    assert exc_info.value.status_code == status_code
    assert attempts == 1
    assert sleeps == []


def test_exhausting_max_retries_reraises_last_error_without_extra_sleep() -> None:
    attempts = 0
    sleeps: list[float] = []

    def always_timeout() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise TimeoutError(f"timeout #{attempts}")
        raise TransientModelError(504)

    with pytest.raises(TransientModelError) as exc_info:
        retry_model_call(
            always_timeout,
            max_retries=2,
            base_delay=0.5,
            max_delay=8.0,
            sleep_fn=sleeps.append,
            rng=random.Random(9),
        )

    assert exc_info.value.status_code == 504
    assert attempts == 3  # 1 intento inicial + 2 reintentos
    assert len(sleeps) == 2


def test_max_retries_zero_executes_once_and_never_sleeps() -> None:
    attempts = 0
    sleeps: list[float] = []

    def fail_once() -> None:
        nonlocal attempts
        attempts += 1
        raise TransientModelError(500)

    with pytest.raises(TransientModelError):
        retry_model_call(fail_once, max_retries=0, sleep_fn=sleeps.append)

    assert attempts == 1
    assert sleeps == []


async def test_async_retry_model_call_with_virtual_sleep() -> None:
    attempts = 0
    sleeps: list[float] = []

    class CustomHttpException(Exception):
        def __init__(self, status_code: int, retry_after: float | None = None) -> None:
            super().__init__(f"HTTP {status_code}")
            self.status_code = status_code
            self.retry_after = retry_after

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    async def flaky_async() -> dict[str, int]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise CustomHttpException(429, retry_after=3.0)
        if attempts == 2:
            raise TimeoutError("gateway timeout")
        return {"tokens": 42}

    result = await async_retry_model_call(
        flaky_async,
        max_retries=3,
        base_delay=1.0,
        max_delay=10.0,
        sleep_fn=fake_sleep,
        rng=random.Random(5),
    )

    assert result == {"tokens": 42}
    assert attempts == 3
    assert len(sleeps) == 2
    assert sleeps[0] >= 3.0


async def test_async_retry_aborts_on_permanent_http_status_attribute() -> None:
    attempts = 0
    sleeps: list[float] = []

    class UnauthorizedError(Exception):
        status_code = 401

    async def bad_auth() -> str:
        nonlocal attempts
        attempts += 1
        raise UnauthorizedError("invalid api key")

    with pytest.raises(UnauthorizedError):
        await async_retry_model_call(bad_auth, max_retries=3, sleep_fn=sleeps.append)

    assert attempts == 1
    assert sleeps == []


def test_invalid_retry_configuration_raises_value_error() -> None:
    with pytest.raises(ValueError):
        retry_model_call(lambda: "ok", max_retries=-1)
    with pytest.raises(ValueError):
        retry_model_call(lambda: "ok", base_delay=-0.1)
    with pytest.raises(ValueError):
        compute_backoff_delay(-1)
