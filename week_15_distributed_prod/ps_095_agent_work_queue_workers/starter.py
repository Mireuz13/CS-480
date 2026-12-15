from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass


@dataclass(slots=True)
class QueuedTask:
    """Queued unit of agent work with attempt counter and lease deadline."""

    task_id: str
    payload: str
    attempts: int = 0
    leased_by: str | None = None
    lease_expires_at: float | None = None
    last_error: str | None = None


@dataclass(frozen=True, slots=True)
class WorkerPoolStats:
    """Final queue accounting after workers drain pending items."""

    completed_ids: list[str]
    dlq_ids: list[str]
    results: dict[str, str]


class AgentWorkQueue:
    """In-memory reliable work queue supporting visibility leases, retries, and DLQ."""

    def __init__(self, *, max_attempts: int = 3) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self.max_attempts = max_attempts
        self.dead_letter: list[QueuedTask] = []
        self.completed: set[str] = set()

    def enqueue(self, task_id: str, payload: str) -> None:
        """Add a new pending task to the tail of the queue."""
        raise NotImplementedError("Implement idempotent task enqueue.")

    def lease(self, worker_id: str, *, now: float, visibility_timeout: float = 30.0) -> QueuedTask | None:
        """Lease next pending task to worker_id up to visibility_timeout."""
        raise NotImplementedError("Implement visibility-timeout lease acquisition.")

    def ack(self, task_id: str) -> None:
        """Acknowledge successful completion of an in-flight task."""
        raise NotImplementedError("Implement in-flight task acknowledgment.")

    def nack(self, task_id: str, error: str) -> str:
        """Requeue failed task for retry or move to dead_letter when max_attempts reached."""
        raise NotImplementedError("Implement retry-or-DLQ negative acknowledgment.")

    def reclaim_expired(self, now: float) -> list[str]:
        """Reclaim any in-flight tasks whose visibility lease expired on or before now."""
        raise NotImplementedError("Implement expired lease reclamation.")

    def pending_count(self) -> int:
        """Return number of pending tasks waiting to be leased."""
        raise NotImplementedError("Implement pending task counter.")


AsyncTaskHandler = Callable[[QueuedTask], Awaitable[str]]


async def run_worker_pool(
    queue: AgentWorkQueue,
    handler: AsyncTaskHandler,
    *,
    num_workers: int = 2,
    now_fn: Callable[[], float] | None = None,
) -> WorkerPoolStats:
    """Run async worker pool draining queue into completed or dead_letter."""
    raise NotImplementedError("Implement concurrent queue worker loop.")
