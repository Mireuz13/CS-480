"""py_05: Decoradores Parametrizados con Estado (py_05_decorators_with_state).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `ttl_lru_cache`, `log_calls` y `rate_limit`.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_05_decorators_with_state/test_solution.py -v
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ParamSpec, Protocol, TypeVar

P = ParamSpec("P")
R_co = TypeVar("R_co", covariant=True)


class RateLimitExceededError(RuntimeError):
    """Se lanza cuando una función supera su cuota dentro de la ventana deslizante."""


@dataclass(frozen=True, slots=True)
class CacheStats:
    """Estadísticas observables de `ttl_lru_cache`."""

    hits: int
    misses: int
    maxsize: int
    currsize: int


@dataclass(frozen=True, slots=True)
class CallLogEntry:
    """Entrada estructurada generada por `log_calls`."""

    function_name: str
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    result: Any = None
    error: str | None = None


class CachedFunction(Protocol[P, R_co]):
    """Protocolo para funciones decoradas con `ttl_lru_cache`."""

    __name__: str
    __doc__: str | None
    __wrapped__: Callable[..., Any]

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R_co: ...

    def cache_info(self) -> CacheStats: ...

    def cache_clear(self) -> None: ...


class TTLCacheDecorator(Protocol):
    """Protocolo del decorador retornado por `ttl_lru_cache(...)`."""

    def __call__(self, func: Callable[P, R_co]) -> CachedFunction[P, R_co]: ...


class FunctionDecorator(Protocol):
    """Protocolo genérico de un decorador que preserva la firma `Callable[P, R_co]`."""

    def __call__(self, func: Callable[P, R_co]) -> Callable[P, R_co]: ...


def ttl_lru_cache(
    maxsize: int = 128,
    ttl_seconds: float = 60.0,
    clock: Callable[[], float] = time.monotonic,
) -> TTLCacheDecorator:
    """Decorador con caché LRU acotada por `maxsize` y expiración por `ttl_seconds`.

    Raises:
        ValueError: Si `maxsize < 0` o `ttl_seconds <= 0`.
    """
    raise NotImplementedError("TODO: Implementa ttl_lru_cache en starter.py")


def log_calls(sink: list[CallLogEntry]) -> FunctionDecorator:
    """Decorador que registra argumentos, retorno o error de cada llamada en `sink`."""
    raise NotImplementedError("TODO: Implementa log_calls en starter.py")


def rate_limit(
    max_calls: int,
    period_seconds: float,
    clock: Callable[[], float] = time.monotonic,
) -> FunctionDecorator:
    """Decorador limitador de tasa por ventana deslizante usando `clock`.

    Raises:
        ValueError: Si `max_calls <= 0` o `period_seconds <= 0`.
    """
    raise NotImplementedError("TODO: Implementa rate_limit en starter.py")
