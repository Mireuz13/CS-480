from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ShutdownAudit:
    """Accounting report proving whether any started tasks were dropped during SIGTERM."""

    completed_ids: list[str]
    requeued_ids: list[str]
    dropped_ids: list[str]


async def run_graceful_worker(
    queue: deque[str],
    process_task: Callable[[str], Coroutine[Any, Any, None]],
    shutdown_event: asyncio.Event,
    *,
    drain_timeout_seconds: float = 0.1,
) -> ShutdownAudit:
    """BUGGY STARTER: immediately cancels active work upon shutdown without draining or requeuing."""
    completed: list[str] = []
    dropped: list[str] = []

    while queue and not shutdown_event.is_set():
        task_id = queue.popleft()
        task_coro = asyncio.create_task(process_task(task_id))
        shutdown_waiter = asyncio.create_task(shutdown_event.wait())
        done, pending = await asyncio.wait(
            [task_coro, shutdown_waiter],
            return_when=asyncio.FIRST_COMPLETED,
        )
        for p in pending:
            p.cancel()
        if task_coro in done and not task_coro.cancelled():
            await task_coro
            completed.append(task_id)
        else:
            # BUG: cancelled active task and forgot to drain or requeue it!
            dropped.append(task_id)

    return ShutdownAudit(completed_ids=completed, requeued_ids=[], dropped_ids=dropped)
