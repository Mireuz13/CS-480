from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass
from typing import Any, Literal, TypeVar

T = TypeVar("T")


class RetryableError(RuntimeError):
    """Transient upstream failure safe for backoff retry."""


class FatalClientError(ValueError):
    """Non-retryable client failure (400/401) that must fail immediately."""


class BreakerOpenError(RuntimeError):
    """Raised immediately while circuit breaker is open."""


class StaleEpochError(PermissionError):
    """Raised when a stale leader attempts to persist with an obsolete fencing token."""


@dataclass(slots=True)
class ServiceTask:
    """Work item managed inside DurableQueue."""

    task_id: str
    payload: str
    attempts: int = 0
    lease_expires_at: float | None = None
    last_error: str | None = None


@dataclass(frozen=True, slots=True)
class ProbeStatus:
    """Decoupled readiness and liveness status."""

    alive: bool
    ready: bool
    phase: Literal["starting", "ready", "draining"]


@dataclass(frozen=True, slots=True)
class Lease:
    """Exclusive leader lease carrying monotonic fencing_token."""

    holder_id: str
    fencing_token: int
    expires_at: float


class DurableQueue:
    """Reliable work queue with visibility timeouts, retries, and dead-letter queue."""

    def __init__(self, *, max_attempts: int = 3) -> None:
        self.max_attempts = max_attempts
        self.completed: set[str] = set()
        self.dlq: list[ServiceTask] = []

    def enqueue(self, task_id: str, payload: str) -> None:
        """Add unique pending task."""
        raise NotImplementedError("Implement idempotent enqueue.")

    def lease(self, *, now: float, visibility_timeout: float = 30.0) -> ServiceTask | None:
        """Lease next task incrementing attempts."""
        raise NotImplementedError("Implement visibility lease.")

    def ack(self, task_id: str) -> None:
        """Confirm completion."""
        raise NotImplementedError("Implement task ack.")

    def nack(self, task_id: str, error: str) -> str:
        """Requeue or move to dlq when max_attempts reached."""
        raise NotImplementedError("Implement nack retry/DLQ transition.")

    def reclaim_expired(self, *, now: float) -> list[str]:
        """Recover expired in-flight leases."""
        raise NotImplementedError("Implement expired lease reclamation.")

    def counts(self) -> tuple[int, int, int, int]:
        """Return (pending, in_flight, completed, dlq)."""
        raise NotImplementedError("Implement queue telemetry counts.")


class HealthController:
    """Warm-up aware probe controller separating readiness and liveness."""

    def __init__(self, *, startup_grace_seconds: float = 30.0, failure_threshold: int = 3) -> None:
        self.startup_grace_seconds = startup_grace_seconds
        self.failure_threshold = failure_threshold

    def evaluate(
        self,
        *,
        started_at: float,
        now: float,
        ready_flag: bool,
        draining: bool,
        consecutive_failures: int,
    ) -> ProbeStatus:
        """Compute ProbeStatus without killing warmup pods inside grace window."""
        raise NotImplementedError("Implement decoupled warmup-safe health probe evaluation.")


def scale_replicas(
    *,
    current_replicas: int,
    queue_depth: int,
    in_flight: int,
    cpu_percent: float,
    target_concurrency: int,
    min_replicas: int,
    max_replicas: int,
    since_last_scale_up: float,
    cooldown_seconds: float = 60.0,
) -> int:
    """Compute target replicas using I/O work pressure and scale-down cooldown."""
    raise NotImplementedError("Implement queue-aware LLM worker autoscaler.")


class LeaderFenceCoordinator:
    """Exclusive leader lease store paired with fencing-token state validation."""

    def acquire(self, node_id: str, *, now: float, ttl: float) -> Lease | None:
        """Acquire or return active lease, bumping fencing_token monotonically."""
        raise NotImplementedError("Implement lease acquisition.")

    def fenced_commit(self, fencing_token: int, key: str, value: str) -> None:
        """Commit value only if fencing_token >= max_seen_token."""
        raise NotImplementedError("Implement stale zombie fencing rejection.")

    def read_committed(self, key: str) -> str | None:
        """Read committed value."""
        raise NotImplementedError("Implement read_committed.")


class ResilientUpstreamCaller:
    """Retry-with-jitter + 3-state CircuitBreaker wrapper for upstream calls."""

    def __init__(self, *, failure_threshold: int = 3, recovery_timeout: float = 10.0) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state: Literal["closed", "open", "half_open"] = "closed"

    async def call(
        self,
        op: Callable[[], Awaitable[T]],
        *,
        max_retries: int = 2,
        now_fn: Callable[[], float],
        sleep_fn: Callable[[float], Awaitable[None]] | None = None,
        rng: random.Random | None = None,
    ) -> T:
        """Invoke op guarded by circuit breaker and jittered transient retries."""
        raise NotImplementedError("Implement async circuit-breaker-guarded call.")


async def serve_until_shutdown(
    queue: DurableQueue,
    handler: Callable[[ServiceTask], Coroutine[Any, Any, None]],
    shutdown_event: asyncio.Event,
    *,
    drain_timeout: float = 0.05,
    now_fn: Callable[[], float],
) -> tuple[list[str], list[str]]:
    """Process queue items cleanly and drain or requeue active task on shutdown_event."""
    raise NotImplementedError("Implement graceful shutdown drain-or-requeue worker loop.")
