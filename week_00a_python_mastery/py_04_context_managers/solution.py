"""Solución de referencia para py_04: Context Managers Síncronos y Asíncronos."""
from __future__ import annotations

import inspect
import os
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
        self._clock = clock
        self._start: float | None = None
        self.elapsed: float | None = None

    def __enter__(self) -> LatencyTimer:
        self.elapsed = None
        self._start = self._clock()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> Literal[False]:
        if self._start is not None:
            self.elapsed = self._clock() - self._start
        return False


@contextmanager
def temporary_env(
    overrides: Mapping[str, str | None],
    env: MutableMapping[str, str] | None = None,
) -> Iterator[MutableMapping[str, str]]:
    """Aplica variables temporales en `env` (o `os.environ`) y las restaura al salir."""
    target: MutableMapping[str, str] = os.environ if env is None else env
    sentinel = object()
    previous: dict[str, str | object] = {}

    for key, value in overrides.items():
        previous[key] = target.get(key, sentinel)
        if value is None:
            target.pop(key, None)
        else:
            target[key] = value

    try:
        yield target
    finally:
        for key, old_value in previous.items():
            if old_value is sentinel:
                target.pop(key, None)
            elif isinstance(old_value, str):
                target[key] = old_value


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
        self._ledger = ledger
        self._estimated_cost = estimated_cost
        self._clock = clock
        self._on_cleanup = on_cleanup
        self._start: float | None = None
        self._active = False
        self.elapsed: float | None = None

    async def __aenter__(self) -> AsyncBudgetGuard:
        if self._ledger.limit_usd < 0.0:
            raise ValueError("ledger.limit_usd must be >= 0.0.")
        if self._estimated_cost < 0.0:
            raise ValueError("estimated_cost must be >= 0.0.")
        if self._ledger.spent_usd + self._estimated_cost > self._ledger.limit_usd:
            raise BudgetExceededError(
                f"Estimated cost {self._estimated_cost:.4f} exceeds remaining budget "
                f"({self._ledger.limit_usd - self._ledger.spent_usd:.4f})."
            )

        self.elapsed = None
        self._start = self._clock()
        self._ledger.active_sessions += 1
        self._active = True
        return self

    def spend(self, amount: float) -> float:
        if not self._active:
            raise RuntimeError("AsyncBudgetGuard.spend() must be called inside an active 'async with' block.")
        if amount < 0.0:
            raise ValueError("amount must be >= 0.0.")
        if self._ledger.spent_usd + amount > self._ledger.limit_usd:
            raise BudgetExceededError(
                f"Charge {amount:.4f} exceeds budget limit {self._ledger.limit_usd:.4f} "
                f"(already spent {self._ledger.spent_usd:.4f})."
            )
        self._ledger.spent_usd += amount
        return self._ledger.spent_usd

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> Literal[False]:
        try:
            if self._start is not None:
                self.elapsed = self._clock() - self._start
            if self._on_cleanup is not None:
                maybe_awaitable = self._on_cleanup()
                if inspect.isawaitable(maybe_awaitable):
                    await maybe_awaitable
        finally:
            if self._active:
                self._active = False
                self._ledger.active_sessions -= 1
                self._ledger.cleaned_up_sessions += 1
        return False
