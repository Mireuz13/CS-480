"""Suite determinista pytest para w00_04: Decorador @retry con Backoff Exponencial.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import inspect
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
retry = mod.retry


def test_succeeds_first_attempt_without_sleeping() -> None:
    sleeps: list[float] = []
    calls = 0

    @retry(max_attempts=3, backoff_base=1.0, retry_on=(TimeoutError,), sleep_fn=sleeps.append)
    def fetch() -> str:
        nonlocal calls
        calls += 1
        return "ok"

    assert fetch() == "ok"
    assert calls == 1
    assert sleeps == []


def test_retries_transient_error_then_succeeds() -> None:
    sleeps: list[float] = []
    attempts = 0

    @retry(max_attempts=3, backoff_base=1.0, retry_on=(TimeoutError,), sleep_fn=sleeps.append)
    def flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise TimeoutError(f"transient #{attempts}")
        return "recovered"

    assert flaky() == "recovered"
    assert attempts == 3
    assert sleeps == [1.0, 2.0]


def test_exhausts_three_retries_with_1_2_4_exponential_backoff() -> None:
    sleeps: list[float] = []
    attempts = 0

    @retry(
        max_attempts=4,
        backoff_base=1.0,
        retry_on=(ConnectionError,),
        sleep_fn=sleeps.append,
    )
    def always_down() -> None:
        nonlocal attempts
        attempts += 1
        raise ConnectionError("service unavailable")

    with pytest.raises(ConnectionError, match="service unavailable"):
        always_down()

    assert attempts == 4
    assert sleeps == [1.0, 2.0, 4.0]


def test_custom_backoff_base_and_zero_backoff() -> None:
    half_sleeps: list[float] = []

    @retry(max_attempts=4, backoff_base=0.5, retry_on=(RuntimeError,), sleep_fn=half_sleeps.append)
    def fail_half() -> None:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        fail_half()
    assert half_sleeps == [0.5, 1.0, 2.0]

    zero_sleeps: list[float] = []

    @retry(max_attempts=3, backoff_base=0.0, retry_on=(RuntimeError,), sleep_fn=zero_sleeps.append)
    def fail_zero() -> None:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        fail_zero()
    assert zero_sleeps == [0.0, 0.0]


def test_non_retryable_exception_propagates_immediately() -> None:
    sleeps: list[float] = []
    attempts = 0

    @retry(max_attempts=4, backoff_base=1.0, retry_on=(TimeoutError,), sleep_fn=sleeps.append)
    def bad_request() -> None:
        nonlocal attempts
        attempts += 1
        raise ValueError("400 invalid payload")

    with pytest.raises(ValueError, match="400 invalid payload"):
        bad_request()

    assert attempts == 1
    assert sleeps == []


def test_retry_on_multiple_types_and_subclasses() -> None:
    sleeps: list[float] = []
    sequence: list[Exception] = [ConnectionResetError("reset"), TimeoutError("slow")]

    @retry(
        max_attempts=3,
        backoff_base=1.0,
        retry_on=(OSError, TimeoutError),
        sleep_fn=sleeps.append,
    )
    def recover() -> str:
        if sequence:
            raise sequence.pop(0)
        return "done"

    assert recover() == "done"
    assert sleeps == [1.0, 2.0]


def test_preserves_function_metadata_with_functools_wraps() -> None:
    @retry(max_attempts=2, backoff_base=0.1, retry_on=(RuntimeError,), sleep_fn=lambda _: None)
    def documented_call(query: str, limit: int = 5) -> str:
        """Consulta el índice de documentos."""
        return f"{query}:{limit}"

    assert documented_call.__name__ == "documented_call"
    assert documented_call.__doc__ == "Consulta el índice de documentos."
    assert hasattr(documented_call, "__wrapped__")
    sig = inspect.signature(documented_call)
    assert list(sig.parameters) == ["query", "limit"]


def test_independent_invocations_reset_attempts_and_forward_args() -> None:
    sleeps: list[float] = []
    calls_by_key: dict[str, int] = {}

    @retry(max_attempts=2, backoff_base=1.0, retry_on=(RuntimeError,), sleep_fn=sleeps.append)
    def run_job(job_id: str, *, multiplier: int = 1) -> int:
        calls_by_key[job_id] = calls_by_key.get(job_id, 0) + 1
        if calls_by_key[job_id] == 1:
            raise RuntimeError("first try fails")
        return 10 * multiplier

    assert run_job("a", multiplier=2) == 20
    assert run_job("b", multiplier=3) == 30
    assert sleeps == [1.0, 1.0]


@pytest.mark.parametrize(
    ("kwargs", "exc_type"),
    [
        ({"max_attempts": 0}, ValueError),
        ({"max_attempts": -2}, ValueError),
        ({"max_attempts": True}, ValueError),
        ({"backoff_base": -1.0}, ValueError),
        ({"backoff_base": float("nan")}, ValueError),
        ({"retry_on": ()}, ValueError),
        ({"retry_on": (int,)}, ValueError),
        ({"sleep_fn": "not-callable"}, TypeError),
    ],
)
def test_invalid_retry_configuration_raises(
    kwargs: dict[str, object], exc_type: type[Exception]
) -> None:
    with pytest.raises(exc_type):
        retry(**kwargs)  # type: ignore[arg-type]
