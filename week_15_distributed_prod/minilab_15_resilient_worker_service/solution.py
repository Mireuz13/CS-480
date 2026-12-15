from __future__ import annotations

import asyncio
import math
import random
from collections import deque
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
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self.max_attempts = max_attempts
        self._pending: deque[ServiceTask] = deque()
        self._in_flight: dict[str, ServiceTask] = {}
        self.completed: set[str] = set()
        self.dlq: list[ServiceTask] = []

    def enqueue(self, task_id: str, payload: str) -> None:
        """Add unique pending task."""
        if task_id in self.completed or task_id in self._in_flight:
            return
        if any(t.task_id == task_id for t in self._pending):
            return
        self._pending.append(ServiceTask(task_id=task_id, payload=payload))

    def lease(self, *, now: float, visibility_timeout: float = 30.0) -> ServiceTask | None:
        """Lease next task incrementing attempts."""
        if not self._pending:
            return None
        task = self._pending.popleft()
        task.attempts += 1
        task.lease_expires_at = now + visibility_timeout
        self._in_flight[task.task_id] = task
        return task

    def ack(self, task_id: str) -> None:
        """Confirm completion."""
        task = self._in_flight.pop(task_id, None)
        if task is None:
            raise KeyError(f"Unknown in-flight task {task_id!r}")
        task.lease_expires_at = None
        self.completed.add(task_id)

    def nack(self, task_id: str, error: str) -> str:
        """Requeue or move to dlq when max_attempts reached."""
        task = self._in_flight.pop(task_id, None)
        if task is None:
            raise KeyError(f"Unknown in-flight task {task_id!r}")
        task.lease_expires_at = None
        task.last_error = error
        if task.attempts >= self.max_attempts:
            self.dlq.append(task)
            return "dlq"
        self._pending.append(task)
        return "requeued"

    def requeue_shutdown(self, task_id: str) -> None:
        """Return task pulled during graceful shutdown without consuming retry attempts."""
        task = self._in_flight.pop(task_id, None)
        if task is None:
            raise KeyError(f"Unknown in-flight task {task_id!r}")
        task.attempts = max(0, task.attempts - 1)
        task.lease_expires_at = None
        self._pending.appendleft(task)

    def reclaim_expired(self, *, now: float) -> list[str]:
        """Recover expired in-flight leases."""
        expired = [
            tid
            for tid, task in sorted(self._in_flight.items())
            if task.lease_expires_at is not None and task.lease_expires_at <= now
        ]
        for tid in expired:
            self.nack(tid, "lease_expired")
        return expired

    def counts(self) -> tuple[int, int, int, int]:
        """Return (pending, in_flight, completed, dlq)."""
        return (len(self._pending), len(self._in_flight), len(self.completed), len(self.dlq))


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
        if draining:
            return ProbeStatus(alive=True, ready=False, phase="draining")
        if not ready_flag:
            alive = (now - started_at) <= self.startup_grace_seconds
            return ProbeStatus(alive=alive, ready=False, phase="starting")
        alive = consecutive_failures < self.failure_threshold
        ready = alive and consecutive_failures == 0
        return ProbeStatus(alive=alive, ready=ready, phase="ready")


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
    if min_replicas < 1 or max_replicas < min_replicas or target_concurrency < 1:
        raise ValueError("Invalid autoscaler policy bounds")
    work = max(0, queue_depth + in_flight)
    needed = math.ceil(work / target_concurrency)
    desired = max(min_replicas, min(max_replicas, needed))
    if desired < current_replicas and since_last_scale_up < cooldown_seconds:
        return min(max_replicas, current_replicas)
    return desired


class LeaderFenceCoordinator:
    """Exclusive leader lease store paired with fencing-token state validation."""

    def __init__(self) -> None:
        self._epoch = 0
        self._lease: Lease | None = None
        self._max_seen_token = 0
        self._kv: dict[str, str] = {}

    def acquire(self, node_id: str, *, now: float, ttl: float) -> Lease | None:
        """Acquire or return active lease, bumping fencing_token monotonically."""
        if ttl <= 0:
            raise ValueError("ttl must be positive")
        if self._lease is None or now >= self._lease.expires_at:
            self._epoch += 1
            self._lease = Lease(holder_id=node_id, fencing_token=self._epoch, expires_at=now + ttl)
            return self._lease
        if self._lease.holder_id == node_id:
            return self._lease
        return None

    def fenced_commit(self, fencing_token: int, key: str, value: str) -> None:
        """Commit value only if fencing_token >= max_seen_token."""
        if fencing_token < 1 or fencing_token < self._max_seen_token:
            raise StaleEpochError(f"Rejected stale token {fencing_token} < {self._max_seen_token}")
        self._max_seen_token = fencing_token
        self._kv[key] = value

    def read_committed(self, key: str) -> str | None:
        """Read committed value."""
        return self._kv.get(key)


class ResilientUpstreamCaller:
    """Retry-with-jitter + 3-state CircuitBreaker wrapper for upstream calls."""

    def __init__(self, *, failure_threshold: int = 3, recovery_timeout: float = 10.0) -> None:
        if failure_threshold < 1 or recovery_timeout <= 0:
            raise ValueError("Invalid ResilientUpstreamCaller parameters")
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state: Literal["closed", "open", "half_open"] = "closed"
        self._failures = 0
        self._opened_at: float | None = None

    def _gate(self, now: float) -> None:
        if self.state == "closed":
            return
        if self.state == "open":
            assert self._opened_at is not None
            if (now - self._opened_at) >= self.recovery_timeout:
                self.state = "half_open"
                return
            raise BreakerOpenError("Upstream breaker OPEN")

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
        rand = rng or random.Random(7)
        sleeper = sleep_fn or asyncio.sleep
        last_exc: Exception | None = None

        for attempt in range(max_retries + 1):
            self._gate(now_fn())
            try:
                res = await op()
            except FatalClientError:
                raise
            except RetryableError as exc:
                last_exc = exc
                self._failures += 1
                if self.state == "half_open" or self._failures >= self.failure_threshold:
                    self.state = "open"
                    self._opened_at = now_fn()
                if attempt == max_retries or self.state == "open":
                    break
                delay = rand.uniform(0.0, min(1.0, 0.1 * (2**attempt)))
                await sleeper(delay)
            else:
                self._failures = 0
                self._opened_at = None
                self.state = "closed"
                return res

        assert last_exc is not None
        raise last_exc


async def serve_until_shutdown(
    queue: DurableQueue,
    handler: Callable[[ServiceTask], Coroutine[Any, Any, None]],
    shutdown_event: asyncio.Event,
    *,
    drain_timeout: float = 0.05,
    now_fn: Callable[[], float],
) -> tuple[list[str], list[str]]:
    """Process queue items cleanly and drain or requeue active task on shutdown_event."""
    acked: list[str] = []
    requeued: list[str] = []

    while not shutdown_event.is_set():
        task = queue.lease(now=now_fn())
        if task is None:
            break
        work = asyncio.create_task(handler(task))
        stop_wait = asyncio.create_task(shutdown_event.wait())
        done, _ = await asyncio.wait([work, stop_wait], return_when=asyncio.FIRST_COMPLETED)
        if not stop_wait.done():
            stop_wait.cancel()

        if work in done:
            try:
                await work
            except Exception as exc:
                queue.nack(task.task_id, str(exc))
            else:
                queue.ack(task.task_id)
                acked.append(task.task_id)
            continue

        try:
            await asyncio.wait_for(asyncio.shield(work), timeout=drain_timeout)
        except TimeoutError:
            work.cancel()
            try:
                await work
            except asyncio.CancelledError:
                pass
            queue.requeue_shutdown(task.task_id)
            requeued.append(task.task_id)
        except Exception as exc:
            queue.nack(task.task_id, str(exc))
        else:
            queue.ack(task.task_id)
            acked.append(task.task_id)

    return (acked, requeued)
