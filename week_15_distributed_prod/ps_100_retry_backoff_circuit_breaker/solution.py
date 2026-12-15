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
        self._state: CircuitState = "closed"
        self._failure_count = 0
        self._opened_at: float | None = None
        self._half_open_probes = 0

    @property
    def state(self) -> CircuitState:
        """Current circuit breaker state."""
        return self._state

    def before_call(self, *, now: float) -> None:
        """Allow call or raise CircuitOpenError when open / half_open probe budget exhausted."""
        if self._state == "closed":
            return
        if self._state == "open":
            assert self._opened_at is not None
            if (now - self._opened_at) >= self.recovery_timeout:
                self._state = "half_open"
                self._half_open_probes = 1
                return
            raise CircuitOpenError("Circuit breaker is OPEN; failing fast without upstream call")
        # half_open state: allow only limited probe concurrency
        if self._half_open_probes >= self.half_open_max_calls:
            raise CircuitOpenError("Circuit breaker HALF_OPEN probe limit reached")
        self._half_open_probes += 1

    def record_success(self) -> None:
        """Reset failure streak and close circuit when probe succeeds."""
        self._failure_count = 0
        self._opened_at = None
        self._half_open_probes = 0
        self._state = "closed"

    def record_failure(self, *, now: float) -> None:
        """Increment transient failure count and trip open when threshold crossed."""
        if self._state == "half_open":
            self._state = "open"
            self._opened_at = now
            self._half_open_probes = 0
            return
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            self._state = "open"
            self._opened_at = now


def compute_jittered_backoff(
    attempt_index: int,
    *,
    base_delay: float = 0.1,
    max_delay: float = 2.0,
    rng: random.Random | None = None,
) -> float:
    """Compute bounded full-jitter exponential backoff delay for retry attempt_index >= 0."""
    if attempt_index < 0 or base_delay < 0.0 or max_delay < 0.0:
        raise ValueError("Backoff parameters must be non-negative")
    cap = min(max_delay, base_delay * (2**attempt_index))
    rand = rng or random.Random(attempt_index)
    return float(rand.uniform(0.0, cap))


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
    if max_retries < 0:
        raise ValueError("max_retries must be non-negative")

    rand = rng or random.Random(42)
    last_exc: Exception | None = None

    for attempt in range(max_retries + 1):
        breaker.before_call(now=clock())
        try:
            out = op()
        except NonRetryableClientError:
            raise
        except TransientUpstreamError as exc:
            last_exc = exc
            breaker.record_failure(now=clock())
            if attempt == max_retries or breaker.state == "open":
                break
            delay = compute_jittered_backoff(
                attempt, base_delay=base_delay, max_delay=max_delay, rng=rand
            )
            sleep_fn(delay)
        else:
            breaker.record_success()
            return out

    assert last_exc is not None
    raise last_exc
