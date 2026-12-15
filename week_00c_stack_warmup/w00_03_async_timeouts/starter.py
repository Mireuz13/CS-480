"""w00_03: Concurrencia Asíncrona con Timeouts Individuales (w00_03_async_timeouts).

Semana: week_00c_stack_warmup
Modo: implement | Stack: stack | Dificultad: warmup

Implementa `run_with_individual_timeouts`.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_03_async_timeouts/test_solution.py -v
"""
from __future__ import annotations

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


async def run_with_individual_timeouts(
    tasks: Sequence[Callable[[], Awaitable[T]] | Awaitable[T]],
    timeout_seconds: float,
) -> list[TaskOutcome[T]]:
    """Ejecuta `tasks` concurrentemente con `asyncio.gather` y `asyncio.wait_for`.

    Reglas:
    - Si `timeout_seconds` es inválido (`<= 0`, `NaN` o `bool`), lanza `ValueError`
      (cerrando primero cualquier corrutina sin esperar en `tasks` para evitar warnings).
    - Cada tarea tiene su propio límite de `timeout_seconds` mediante `asyncio.wait_for`.
    - Los timeouts (`TimeoutError`) y excepciones estándar (`Exception`) se capturan por
      tarea como `TaskOutcome(index=..., status="timeout" | "error", error=...)` sin
      abortar ni bloquear al resto.
    - Los resultados se devuelven en el mismo orden de `tasks`.
    - `asyncio.CancelledError` externo debe propagarse sin capturarse.
    """
    raise NotImplementedError("TODO: Implementa run_with_individual_timeouts en starter.py")
