"""py_04: Context Managers Síncronos y Asíncronos (py_04_context_managers).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `LatencyTimer`, `temporary_env` y `AsyncBudgetGuard`.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_04_context_managers/test_solution.py -v
"""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Iterator, Mapping, MutableMapping
from contextlib import contextmanager
from dataclasses import dataclass
from types import TracebackType
from typing import Literal


class BudgetExceededError(RuntimeError):
    """Se lanza cuando una operación supera el presupuesto asignado."""


@dataclass(slots=True)
class BudgetLedger:
    """Estado compartido de presupuesto y sesiones activas."""

    limit_usd: float
    spent_usd: float = 0.0
    active_sessions: int = 0
    cleaned_up_sessions: int = 0


class LatencyTimer:
    """Context manager síncrono para medir latencia con reloj inyectable."""

    def __init__(self, clock: Callable[[], float] = time.perf_counter) -> None:
        self.elapsed: float | None = None
        raise NotImplementedError("TODO: Implementa LatencyTimer.__init__ en starter.py")

    def __enter__(self) -> LatencyTimer:
        raise NotImplementedError("TODO: Implementa LatencyTimer.__enter__ en starter.py")

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> Literal[False]:
        raise NotImplementedError("TODO: Implementa LatencyTimer.__exit__ en starter.py")


@contextmanager
def temporary_env(
    overrides: Mapping[str, str | None],
    env: MutableMapping[str, str] | None = None,
) -> Iterator[MutableMapping[str, str]]:
    """Aplica variables temporales en `env` (o `os.environ`) y las restaura al salir."""
    raise NotImplementedError("TODO: Implementa temporary_env en starter.py")
    yield {}  # pragma: no cover


class AsyncBudgetGuard:
    """Context manager asíncrono con control de presupuesto y limpieza garantizada."""

    def __init__(
        self,
        ledger: BudgetLedger,
        *,
        estimated_cost: float = 0.0,
        clock: Callable[[], float] = time.perf_counter,
        on_cleanup: Callable[[], Awaitable[None] | None] | None = None,
    ) -> None:
        self.elapsed: float | None = None
        raise NotImplementedError("TODO: Implementa AsyncBudgetGuard.__init__ en starter.py")

    async def __aenter__(self) -> AsyncBudgetGuard:
        raise NotImplementedError("TODO: Implementa AsyncBudgetGuard.__aenter__ en starter.py")

    def spend(self, amount: float) -> float:
        """Registra un gasto dentro de la sesión activa respetando `ledger.limit_usd`."""
        raise NotImplementedError("TODO: Implementa AsyncBudgetGuard.spend en starter.py")

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> Literal[False]:
        raise NotImplementedError("TODO: Implementa AsyncBudgetGuard.__aexit__ en starter.py")
