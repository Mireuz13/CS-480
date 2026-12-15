"""Suite determinista pytest para py_05: Decoradores Parametrizados con Estado.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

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
RateLimitExceededError = mod.RateLimitExceededError
CacheStats = mod.CacheStats
CallLogEntry = mod.CallLogEntry
ttl_lru_cache = mod.ttl_lru_cache
log_calls = mod.log_calls
rate_limit = mod.rate_limit


class _ManualClock:
    """Reloj determinista para probar TTL y rate limiting sin `time.sleep`."""

    def __init__(self, initial: float = 0.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_decorators_preserve_function_metadata_via_wraps() -> None:
    logs: list[object] = []
    clock = _ManualClock()

    @log_calls(logs)
    @rate_limit(max_calls=5, period_seconds=10.0, clock=clock)
    @ttl_lru_cache(maxsize=8, ttl_seconds=30.0, clock=clock)
    def summarize(text: str) -> str:
        """Resumen corto del texto."""
        return text.upper()

    assert summarize.__name__ == "summarize"
    assert summarize.__doc__ == "Resumen corto del texto."
    assert hasattr(summarize, "__wrapped__")
    assert summarize("hola") == "HOLA"
    assert summarize.cache_info() == CacheStats(hits=0, misses=1, maxsize=8, currsize=1)


def test_ttl_lru_cache_hit_miss_and_ttl_expiration() -> None:
    clock = _ManualClock(100.0)
    calls = 0

    @ttl_lru_cache(maxsize=4, ttl_seconds=10.0, clock=clock)
    def compute(x: int) -> int:
        nonlocal calls
        calls += 1
        return x * 2

    assert compute(5) == 10
    assert compute(5) == 10
    assert calls == 1
    assert compute.cache_info() == CacheStats(hits=1, misses=1, maxsize=4, currsize=1)

    # Justo antes de expirar (< 10s): sigue siendo hit
    clock.advance(9.5)
    assert compute(5) == 10
    assert calls == 1
    assert compute.cache_info().hits == 2

    # Al alcanzar el TTL (>= 10s desde creación): expira y recalcula
    clock.advance(0.5)
    assert compute(5) == 10
    assert calls == 2
    assert compute.cache_info() == CacheStats(hits=2, misses=2, maxsize=4, currsize=1)


def test_ttl_lru_cache_evicts_least_recently_used_entry() -> None:
    clock = _ManualClock()
    evaluated: list[str] = []

    @ttl_lru_cache(maxsize=2, ttl_seconds=60.0, clock=clock)
    def echo(key: str) -> str:
        evaluated.append(key)
        return key.upper()

    assert echo("a") == "A"
    assert echo("b") == "B"
    # Acceder a "a" la convierte en MRU; "b" queda como LRU
    assert echo("a") == "A"
    # Insertar "c" debe expulsar a "b"
    assert echo("c") == "C"

    assert evaluated == ["a", "b", "c"]
    assert echo("a") == "A"
    assert evaluated == ["a", "b", "c"]
    assert echo("b") == "B"
    assert evaluated == ["a", "b", "c", "b"]


def test_ttl_lru_cache_distinguishes_kwargs_clears_and_skips_errors() -> None:
    clock = _ManualClock()
    attempts = 0

    @ttl_lru_cache(maxsize=4, ttl_seconds=30.0, clock=clock)
    def combine(a: object, b: object = None) -> str:
        nonlocal attempts
        attempts += 1
        if a == "fail":
            raise ValueError("bad input")
        return f"{a}:{b}"

    assert combine(1, b=2) == "1:2"
    assert combine(1, ("b", 2)) == "1:('b', 2)"
    assert attempts == 2

    with pytest.raises(ValueError, match="bad input"):
        combine("fail")
    assert combine.cache_info().currsize == 2

    combine.cache_clear()
    assert combine.cache_info() == CacheStats(hits=0, misses=0, maxsize=4, currsize=0)


def test_ttl_lru_cache_maxsize_zero_disables_caching() -> None:
    clock = _ManualClock()
    calls = 0

    @ttl_lru_cache(maxsize=0, ttl_seconds=10.0, clock=clock)
    def ping(x: int) -> int:
        nonlocal calls
        calls += 1
        return x

    assert ping(1) == 1
    assert ping(1) == 1
    assert calls == 2
    assert ping.cache_info() == CacheStats(hits=0, misses=2, maxsize=0, currsize=0)


def test_log_calls_records_success_and_exception() -> None:
    sink: list[Any] = []

    @log_calls(sink)
    def divide(a: int, b: int = 1) -> float:
        return a / b

    assert divide(10, b=2) == 5.0
    with pytest.raises(ZeroDivisionError):
        divide(10, 0)

    assert len(sink) == 2
    assert sink[0] == CallLogEntry(
        function_name="divide",
        args=(10,),
        kwargs={"b": 2},
        result=5.0,
        error=None,
    )
    assert sink[1].function_name == "divide"
    assert sink[1].args == (10, 0)
    assert sink[1].result is None
    assert sink[1].error is not None and "ZeroDivisionError" in sink[1].error


def test_rate_limit_sliding_window_deterministic_clock() -> None:
    clock = _ManualClock(0.0)

    @rate_limit(max_calls=2, period_seconds=10.0, clock=clock)
    def query(prompt: str) -> str:
        return f"ok:{prompt}"

    assert query("p1") == "ok:p1"
    clock.advance(4.0)
    assert query("p2") == "ok:p2"

    # A t=9.0 ambas llamadas siguen dentro de la ventana de 10s
    clock.advance(5.0)
    with pytest.raises(RateLimitExceededError, match="Rate limit exceeded"):
        query("p3")

    # A t=10.0 expira la primera llamada (t=0.0) y vuelve a haber 1 cupo disponible
    clock.advance(1.0)
    assert query("p3") == "ok:p3"


@pytest.mark.parametrize(
    ("maxsize", "ttl_seconds"),
    [(-1, 10.0), (4, 0.0), (4, -5.0)],
)
def test_ttl_lru_cache_rejects_invalid_config(maxsize: int, ttl_seconds: float) -> None:
    with pytest.raises(ValueError):
        ttl_lru_cache(maxsize=maxsize, ttl_seconds=ttl_seconds)


@pytest.mark.parametrize(
    ("max_calls", "period_seconds"),
    [(0, 10.0), (-2, 10.0), (2, 0.0), (2, -1.0)],
)
def test_rate_limit_rejects_invalid_config(max_calls: int, period_seconds: float) -> None:
    with pytest.raises(ValueError):
        rate_limit(max_calls=max_calls, period_seconds=period_seconds)
