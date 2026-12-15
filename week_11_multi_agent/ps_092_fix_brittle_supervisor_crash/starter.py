from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class WorkerSpec:
    """Task unit dispatched by the supervisor."""

    worker_id: str
    payload: str


@dataclass(frozen=True, slots=True)
class SupervisorReport:
    """Aggregated outcome across isolated workers."""

    succeeded: dict[str, str]
    failed: dict[str, str]
    attempts_by_worker: dict[str, int]
    overall_status: Literal["complete", "degraded", "failed"]


WorkerCallable = Callable[[WorkerSpec], Awaitable[str]]


async def run_supervised_batch(
    tasks: Sequence[WorkerSpec],
    worker_fn: WorkerCallable,
    *,
    per_worker_timeout: float = 0.1,
    max_retries: int = 1,
) -> SupervisorReport:
    """BUGGY STARTER: gather propagates first exception and has no per-worker timeout or retries."""
    if not tasks:
        return SupervisorReport(succeeded={}, failed={}, attempts_by_worker={}, overall_status="complete")

    outputs = await asyncio.gather(*(worker_fn(t) for t in tasks))
    succeeded = {t.worker_id: out for t, out in zip(tasks, outputs, strict=True)}
    attempts = {t.worker_id: 1 for t in tasks}
    return SupervisorReport(
        succeeded=succeeded,
        failed={},
        attempts_by_worker=attempts,
        overall_status="complete",
    )
