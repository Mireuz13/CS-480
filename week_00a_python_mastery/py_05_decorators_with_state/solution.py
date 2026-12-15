"""Solución de referencia para py_05: Decoradores Parametrizados con Estado."""
from __future__ import annotations

import functools
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ParamSpec, Protocol, TypeVar, cast

P = ParamSpec("P")
R_co = TypeVar("R_co", covariant=True)

_KWARGS_MARK = object()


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


def _make_cache_key(args: tuple[Any, ...], kwargs: dict[str, Any]) -> tuple[Any, ...]:
    if not kwargs:
        return args
    key_parts: list[Any] = list(args)
    key_parts.append(_KWARGS_MARK)
    for item in sorted(kwargs.items()):
        key_parts.append(item)
    return tuple(key_parts)


def ttl_lru_cache(
    maxsize: int = 128,
    ttl_seconds: float = 60.0,
    clock: Callable[[], float] = time.monotonic,
) -> TTLCacheDecorator:
    """Decorador con caché LRU acotada por `maxsize` y expiración por `ttl_seconds`."""
    if maxsize < 0:
        raise ValueError("maxsize must be >= 0.")
    if ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be > 0.")

    def decorator(func: Callable[P, R_co]) -> CachedFunction[P, R_co]:
        cache: OrderedDict[tuple[Any, ...], tuple[float, R_co]] = OrderedDict()
        hits = 0
        misses = 0

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R_co:
            nonlocal hits, misses
            now = clock()
            key = _make_cache_key(args, kwargs)

            if maxsize == 0:
                misses += 1
                return func(*args, **kwargs)

            entry = cache.get(key)
            if entry is not None:
                created_at, cached_value = entry
                if (now - created_at) < ttl_seconds:
                    hits += 1
                    cache.move_to_end(key)
                    return cached_value
                del cache[key]

            misses += 1
            result = func(*args, **kwargs)
            if len(cache) >= maxsize:
                cache.popitem(last=False)
            cache[key] = (now, result)
            return result

        def cache_info() -> CacheStats:
            return CacheStats(
                hits=hits,
                misses=misses,
                maxsize=maxsize,
                currsize=len(cache),
            )

        def cache_clear() -> None:
            nonlocal hits, misses
            cache.clear()
            hits = 0
            misses = 0

        wrapped: Any = wrapper
        wrapped.cache_info = cache_info
        wrapped.cache_clear = cache_clear
        return cast(CachedFunction[P, R_co], wrapper)

    return cast(TTLCacheDecorator, decorator)


def log_calls(sink: list[CallLogEntry]) -> FunctionDecorator:
    """Decorador que registra argumentos, retorno o error de cada llamada en `sink`."""

    def decorator(func: Callable[P, R_co]) -> Callable[P, R_co]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R_co:
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                sink.append(
                    CallLogEntry(
                        function_name=func.__name__,
                        args=args,
                        kwargs=dict(kwargs),
                        result=None,
                        error=f"{type(exc).__name__}: {exc}",
                    )
                )
                raise
            sink.append(
                CallLogEntry(
                    function_name=func.__name__,
                    args=args,
                    kwargs=dict(kwargs),
                    result=result,
                    error=None,
                )
            )
            return result

        return wrapper

    return cast(FunctionDecorator, decorator)


def rate_limit(
    max_calls: int,
    period_seconds: float,
    clock: Callable[[], float] = time.monotonic,
) -> FunctionDecorator:
    """Decorador limitador de tasa por ventana deslizante usando `clock`."""
    if max_calls <= 0:
        raise ValueError("max_calls must be > 0.")
    if period_seconds <= 0:
        raise ValueError("period_seconds must be > 0.")

    def decorator(func: Callable[P, R_co]) -> Callable[P, R_co]:
        timestamps: deque[float] = deque()

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R_co:
            now = clock()
            while timestamps and (now - timestamps[0]) >= period_seconds:
                timestamps.popleft()

            if len(timestamps) >= max_calls:
                retry_after = period_seconds - (now - timestamps[0])
                raise RateLimitExceededError(
                    f"Rate limit exceeded for {func.__name__}: "
                    f"max {max_calls} calls per {period_seconds}s "
                    f"(retry in {retry_after:.2f}s)."
                )

            timestamps.append(now)
            return func(*args, **kwargs)

        return wrapper

    return cast(FunctionDecorator, decorator)
