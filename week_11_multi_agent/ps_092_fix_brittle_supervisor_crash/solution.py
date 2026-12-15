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


async def _run_isolated(
    spec: WorkerSpec,
    worker_fn: WorkerCallable,
    *,
    per_worker_timeout: float,
    max_retries: int,
) -> tuple[str, bool, str, int]:
    last_err = ""
    for attempt in range(1, max_retries + 2):
        try:
            result = await asyncio.wait_for(worker_fn(spec), timeout=per_worker_timeout)
            return (spec.worker_id, True, result, attempt)
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            last_err = f"TimeoutError: exceeded {per_worker_timeout}s"
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
    return (spec.worker_id, False, last_err, max_retries + 1)


async def run_supervised_batch(
    tasks: Sequence[WorkerSpec],
    worker_fn: WorkerCallable,
    *,
    per_worker_timeout: float = 0.1,
    max_retries: int = 1,
) -> SupervisorReport:
    """Execute workers concurrently isolating exceptions and enforcing per-worker timeouts/retries."""
    if per_worker_timeout <= 0.0:
        raise ValueError("per_worker_timeout must be positive")
    if max_retries < 0:
        raise ValueError("max_retries must be non-negative")
    if not tasks:
        return SupervisorReport(
            succeeded={},
            failed={},
            attempts_by_worker={},
            overall_status="complete",
        )

    outcomes = await asyncio.gather(
        *(
            _run_isolated(
                t,
                worker_fn,
                per_worker_timeout=per_worker_timeout,
                max_retries=max_retries,
            )
            for t in tasks
        )
    )

    succeeded: dict[str, str] = {}
    failed: dict[str, str] = {}
    attempts: dict[str, int] = {}
    for wid, ok, payload, count in outcomes:
        attempts[wid] = count
        if ok:
            succeeded[wid] = payload
        else:
            failed[wid] = payload

    if not failed:
        status: Literal["complete", "degraded", "failed"] = "complete"
    elif succeeded:
        status = "degraded"
    else:
        status = "failed"

    return SupervisorReport(
        succeeded=succeeded,
        failed=failed,
        attempts_by_worker=attempts,
        overall_status=status,
    )
