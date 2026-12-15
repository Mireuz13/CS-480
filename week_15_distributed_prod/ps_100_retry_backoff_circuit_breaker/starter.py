from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import Literal, TypeVar

T = TypeVar("T")
CircuitState = Literal["closed", "open", "half_open"]


class TransientUpstreamError(RuntimeError):
    """Retryable upstream error (e.g., 429, 502/503, transient timeout)."""


class NonRetryableClientError(ValueError):
    """Fatal request error (e.g., 400 Bad Request, 401 Unauthorized) that must NOT retry."""


class CircuitOpenError(RuntimeError):
    """Raised immediately when CircuitBreaker is open (fail-fast)."""


class CircuitBreaker:
    """Three-state circuit breaker (closed -> open -> half_open) with deterministic clock support."""

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        recovery_timeout: float = 10.0,
        half_open_max_calls: int = 1,
    ) -> None:
        if failure_threshold < 1 or recovery_timeout <= 0.0 or half_open_max_calls < 1:
            raise ValueError("Invalid CircuitBreaker configuration")
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls

    @property
    def state(self) -> CircuitState:
        """Current circuit breaker state."""
        raise NotImplementedError("Implement state property.")

    def before_call(self, *, now: float) -> None:
        """Allow call or raise CircuitOpenError when open / half_open probe budget exhausted."""
        raise NotImplementedError("Implement fail-fast guard and half-open probe transition.")

    def record_success(self) -> None:
        """Reset failure streak and close circuit when probe succeeds."""
        raise NotImplementedError("Implement circuit breaker success handler.")

    def record_failure(self, *, now: float) -> None:
        """Increment transient failure count and trip open when threshold crossed."""
        raise NotImplementedError("Implement circuit breaker failure tripping.")


def compute_jittered_backoff(
    attempt_index: int,
    *,
    base_delay: float = 0.1,
    max_delay: float = 2.0,
    rng: random.Random | None = None,
) -> float:
    """Compute bounded full-jitter exponential backoff delay for retry attempt_index >= 0."""
    raise NotImplementedError("Implement full-jitter exponential backoff calculation.")


def execute_with_resilience(
    op: Callable[[], T],
    breaker: CircuitBreaker,
    *,
    max_retries: int = 3,
    base_delay: float = 0.1,
    max_delay: float = 2.0,
    clock: Callable[[], float] = time.monotonic,
    sleep_fn: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
) -> T:
    """Execute op under circuit breaker + selective jittered retry for transient failures only."""
    raise NotImplementedError("Implement selective retry loop integrated with CircuitBreaker.")
