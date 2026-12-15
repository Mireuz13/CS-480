from __future__ import annotations

import asyncio
import time
from collections import deque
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
        self._pending: deque[QueuedTask] = deque()
        self._in_flight: dict[str, QueuedTask] = {}
        self.dead_letter: list[QueuedTask] = []
        self.completed: set[str] = set()

    def enqueue(self, task_id: str, payload: str) -> None:
        """Add a new pending task to the tail of the queue."""
        if task_id in self._in_flight or task_id in self.completed:
            return
        if any(t.task_id == task_id for t in self._pending):
            return
        self._pending.append(QueuedTask(task_id=task_id, payload=payload))

    def lease(self, worker_id: str, *, now: float, visibility_timeout: float = 30.0) -> QueuedTask | None:
        """Lease next pending task to worker_id up to visibility_timeout."""
        if visibility_timeout <= 0:
            raise ValueError("visibility_timeout must be positive")
        if not self._pending:
            return None
        task = self._pending.popleft()
        task.attempts += 1
        task.leased_by = worker_id
        task.lease_expires_at = now + visibility_timeout
        self._in_flight[task.task_id] = task
        return task

    def ack(self, task_id: str) -> None:
        """Acknowledge successful completion of an in-flight task."""
        task = self._in_flight.pop(task_id, None)
        if task is None:
            raise KeyError(f"Task {task_id!r} is not currently in flight")
        task.leased_by = None
        task.lease_expires_at = None
        self.completed.add(task_id)

    def nack(self, task_id: str, error: str) -> str:
        """Requeue failed task for retry or move to dead_letter when max_attempts reached."""
        task = self._in_flight.pop(task_id, None)
        if task is None:
            raise KeyError(f"Task {task_id!r} is not currently in flight")
        task.leased_by = None
        task.lease_expires_at = None
        task.last_error = error
        if task.attempts >= self.max_attempts:
            self.dead_letter.append(task)
            return "dlq"
        self._pending.append(task)
        return "requeued"

    def reclaim_expired(self, now: float) -> list[str]:
        """Reclaim any in-flight tasks whose visibility lease expired on or before now."""
        expired_ids = [
            tid
            for tid, t in sorted(self._in_flight.items())
            if t.lease_expires_at is not None and t.lease_expires_at <= now
        ]
        for tid in expired_ids:
            self.nack(tid, "visibility lease expired")
        return expired_ids

    def pending_count(self) -> int:
        """Return number of pending tasks waiting to be leased."""
        return len(self._pending)


AsyncTaskHandler = Callable[[QueuedTask], Awaitable[str]]


async def run_worker_pool(
    queue: AgentWorkQueue,
    handler: AsyncTaskHandler,
    *,
    num_workers: int = 2,
    now_fn: Callable[[], float] | None = None,
) -> WorkerPoolStats:
    """Run async worker pool draining queue into completed or dead_letter."""
    if num_workers < 1:
        raise ValueError("num_workers must be positive")
    clock = now_fn or time.monotonic
    results: dict[str, str] = {}
    lock = asyncio.Lock()

    async def _worker(wid: str) -> None:
        while True:
            async with lock:
                task = queue.lease(wid, now=clock())
            if task is None:
                return
            try:
                out = await handler(task)
            except Exception as exc:
                async with lock:
                    queue.nack(task.task_id, f"{type(exc).__name__}: {exc}")
            else:
                async with lock:
                    queue.ack(task.task_id)
                    results[task.task_id] = out

    await asyncio.gather(*(_worker(f"worker-{i}") for i in range(num_workers)))
    return WorkerPoolStats(
        completed_ids=sorted(queue.completed),
        dlq_ids=[t.task_id for t in queue.dead_letter],
        results=results,
    )
