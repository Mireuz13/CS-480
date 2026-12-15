"""Solución de referencia para w00_03: Concurrencia Asíncrona con Timeouts Individuales."""
from __future__ import annotations

import asyncio
import inspect
import math
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Generic, Literal, TypeVar

T = TypeVar("T")
TaskStatus = Literal["ok", "timeout", "error"]


@dataclass(frozen=True, slots=True)
class TaskOutcome(Generic[T]):
    """Resultado aislado de una tarea ejecutada con timeout individual."""

    index: int
    status: TaskStatus
    value: T | None = None
    error: str | None = None


async def _execute_with_timeout(
    index: int,
    task: Callable[[], Awaitable[T]] | Awaitable[T],
    timeout_seconds: float,
) -> TaskOutcome[T]:
    """Ejecuta una sola tarea bajo `asyncio.wait_for` aislando timeout y errores."""
    try:
        awaitable = task() if callable(task) else task
        value = await asyncio.wait_for(awaitable, timeout=timeout_seconds)
        return TaskOutcome(index=index, status="ok", value=value, error=None)
    except TimeoutError:
        return TaskOutcome(
            index=index,
            status="timeout",
            value=None,
            error=f"Task {index} exceeded timeout of {timeout_seconds}s.",
        )
    except Exception as exc:
        return TaskOutcome(
            index=index,
            status="error",
            value=None,
            error=f"{type(exc).__name__}: {exc}",
        )


async def run_with_individual_timeouts(
    tasks: Sequence[Callable[[], Awaitable[T]] | Awaitable[T]],
    timeout_seconds: float,
) -> list[TaskOutcome[T]]:
    """Ejecuta `tasks` concurrentemente preservando orden y aislando timeouts/fallos."""
    if (
        isinstance(timeout_seconds, bool)
        or math.isnan(timeout_seconds)
        or timeout_seconds <= 0.0
    ):
        for item in tasks:
            if inspect.iscoroutine(item):
                item.close()
        raise ValueError(f"timeout_seconds must be > 0, got {timeout_seconds!r}.")

    if not tasks:
        return []

    outcomes = await asyncio.gather(
        *(_execute_with_timeout(idx, task, timeout_seconds) for idx, task in enumerate(tasks))
    )
    return list(outcomes)
