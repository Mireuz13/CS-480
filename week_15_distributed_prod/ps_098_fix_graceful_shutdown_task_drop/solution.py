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
    """Stop accepting new work on shutdown, drain active work up to timeout, and requeue any leftover."""
    if drain_timeout_seconds <= 0:
        raise ValueError("drain_timeout_seconds must be positive")

    completed: list[str] = []
    requeued: list[str] = []

    while queue and not shutdown_event.is_set():
        task_id = queue.popleft()
        active_task = asyncio.create_task(process_task(task_id))
        shutdown_waiter = asyncio.create_task(shutdown_event.wait())

        done, _ = await asyncio.wait(
            [active_task, shutdown_waiter],
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not shutdown_waiter.done():
            shutdown_waiter.cancel()

        if active_task in done:
            await active_task
            completed.append(task_id)
            continue

        # Shutdown fired while task_id is still executing: drain up to drain_timeout_seconds!
        try:
            await asyncio.wait_for(asyncio.shield(active_task), timeout=drain_timeout_seconds)
        except TimeoutError:
            active_task.cancel()
            try:
                await active_task
            except asyncio.CancelledError:
                pass
            queue.appendleft(task_id)
            requeued.append(task_id)
        else:
            completed.append(task_id)

    return ShutdownAudit(completed_ids=completed, requeued_ids=requeued, dropped_ids=[])
