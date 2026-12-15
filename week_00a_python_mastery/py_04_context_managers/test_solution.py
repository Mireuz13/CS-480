"""Suite determinista pytest para py_04: Context Managers Síncronos y Asíncronos.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
BudgetExceededError = mod.BudgetExceededError
BudgetLedger = mod.BudgetLedger
LatencyTimer = mod.LatencyTimer
temporary_env = mod.temporary_env
AsyncBudgetGuard = mod.AsyncBudgetGuard


class _SequenceClock:
    """Reloj determinista que devuelve valores prefijados por llamada."""

    def __init__(self, ticks: list[float]) -> None:
        self._ticks = iter(ticks)
        self.calls = 0

    def __call__(self) -> float:
        self.calls += 1
        return next(self._ticks)


def test_latency_timer_measures_deterministic_elapsed() -> None:
    clock = _SequenceClock([10.0, 12.75])
    timer = LatencyTimer(clock=clock)

    assert timer.elapsed is None
    with timer as entered:
        assert entered is timer
        assert timer.elapsed is None

    assert clock.calls == 2
    assert timer.elapsed == pytest.approx(2.75)


def test_latency_timer_records_elapsed_and_propagates_exception() -> None:
    clock = _SequenceClock([100.0, 101.5])
    timer = LatencyTimer(clock=clock)

    with pytest.raises(ValueError, match="boom"):
        with timer:
            raise ValueError("boom")

    assert clock.calls == 2
    assert timer.elapsed == pytest.approx(1.5)


def test_temporary_env_adds_overrides_and_deletes_then_restores() -> None:
    fake_env = {"EXISTING": "old", "TO_REMOVE": "secret"}

    with temporary_env(
        {"EXISTING": "new", "ADDED": "temp", "TO_REMOVE": None, "ABSENT": None},
        env=fake_env,
    ) as active_env:
        assert active_env is fake_env
        assert fake_env["EXISTING"] == "new"
        assert fake_env["ADDED"] == "temp"
        assert "TO_REMOVE" not in fake_env
        assert "ABSENT" not in fake_env

    assert fake_env == {"EXISTING": "old", "TO_REMOVE": "secret"}


def test_temporary_env_restores_real_environ_on_exception() -> None:
    key = "CS480_PY04_TEMP_TEST_KEY"
    os.environ.pop(key, None)

    with pytest.raises(RuntimeError, match="failed"):
        with temporary_env({key: "secret-token"}):
            assert os.environ[key] == "secret-token"
            raise RuntimeError("failed")

    assert key not in os.environ


async def test_async_budget_guard_tracks_spend_latency_and_cleanup() -> None:
    ledger = BudgetLedger(limit_usd=5.0)
    clock = _SequenceClock([1.0, 1.4])
    cleaned: list[str] = []

    async def cleanup() -> None:
        cleaned.append("closed")

    async with AsyncBudgetGuard(ledger, estimated_cost=1.0, clock=clock, on_cleanup=cleanup) as guard:
        assert ledger.active_sessions == 1
        assert guard.spend(1.5) == pytest.approx(1.5)
        assert guard.spend(2.0) == pytest.approx(3.5)

    assert ledger.active_sessions == 0
    assert ledger.cleaned_up_sessions == 1
    assert ledger.spent_usd == pytest.approx(3.5)
    assert guard.elapsed == pytest.approx(0.4)
    assert cleaned == ["closed"]


async def test_async_budget_guard_cleans_up_even_when_block_raises() -> None:
    ledger = BudgetLedger(limit_usd=2.0)
    clock = _SequenceClock([5.0, 6.25])
    events: list[str] = []

    def sync_cleanup() -> None:
        events.append("sync-cleanup")

    with pytest.raises(BudgetExceededError):
        async with AsyncBudgetGuard(ledger, clock=clock, on_cleanup=sync_cleanup) as guard:
            guard.spend(1.25)
            guard.spend(1.00)  # excede 2.0

    assert ledger.active_sessions == 0
    assert ledger.cleaned_up_sessions == 1
    assert ledger.spent_usd == pytest.approx(1.25)
    assert guard.elapsed == pytest.approx(1.25)
    assert events == ["sync-cleanup"]


async def test_async_budget_guard_preflight_rejection_does_not_leak_session() -> None:
    ledger = BudgetLedger(limit_usd=1.0, spent_usd=0.8)
    guard = AsyncBudgetGuard(ledger, estimated_cost=0.5)

    with pytest.raises(BudgetExceededError):
        async with guard:
            pytest.fail("Should not enter context when estimated_cost exceeds budget")

    assert ledger.active_sessions == 0
    assert ledger.cleaned_up_sessions == 0


async def test_async_budget_guard_validates_negative_inputs_and_inactive_spend() -> None:
    ledger = BudgetLedger(limit_usd=5.0)
    guard = AsyncBudgetGuard(ledger)

    with pytest.raises(RuntimeError):
        guard.spend(0.5)

    async with guard:
        with pytest.raises(ValueError):
            guard.spend(-0.1)

    bad_ledger = BudgetLedger(limit_usd=-1.0)
    with pytest.raises(ValueError):
        async with AsyncBudgetGuard(bad_ledger):
            pass
