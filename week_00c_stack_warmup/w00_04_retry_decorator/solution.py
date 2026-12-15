"""Solución de referencia para w00_04: Decorador @retry con Backoff Exponencial."""
from __future__ import annotations

import functools
import math
import time
from collections.abc import Callable
from typing import ParamSpec, Protocol, TypeVar, cast

P = ParamSpec("P")
R_co = TypeVar("R_co", covariant=True)


class RetryDecorator(Protocol):
    """Protocolo de un decorador que preserva la firma `Callable[P, R_co]`."""

    def __call__(self, func: Callable[P, R_co]) -> Callable[P, R_co]: ...


def retry(
    max_attempts: int = 3,
    backoff_base: float = 1.0,
    retry_on: tuple[type[BaseException], ...] = (Exception,),
    sleep_fn: Callable[[float], None] = time.sleep,
) -> RetryDecorator:
    """Decorador parametrizado que reintenta ante `retry_on` con *exponential backoff*."""
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
        raise ValueError(f"max_attempts must be an integer >= 1, got {max_attempts!r}.")
    if isinstance(backoff_base, bool) or math.isnan(backoff_base) or backoff_base < 0.0:
        raise ValueError(f"backoff_base must be >= 0.0, got {backoff_base!r}.")
    if (
        not isinstance(retry_on, tuple)
        or not retry_on
        or not all(isinstance(exc, type) and issubclass(exc, BaseException) for exc in retry_on)
    ):
        raise ValueError("retry_on must be a non-empty tuple of exception classes.")
    if not callable(sleep_fn):
        raise TypeError("sleep_fn must be callable.")

    def decorator(func: Callable[P, R_co]) -> Callable[P, R_co]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R_co:
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except retry_on:
                    if attempt == max_attempts - 1:
                        raise
                    delay = backoff_base * (2**attempt)
                    sleep_fn(delay)
            raise AssertionError("Unreachable")  # pragma: no cover

        return wrapper

    return cast(RetryDecorator, decorator)
