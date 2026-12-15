"""Tests for #105 — Idempotent Tool Execution."""

from __future__ import annotations

import importlib.util
import os
import sys
import time
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_105_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
IdempotencyConflictError = mod.IdempotencyConflictError
IdempotentToolExecutor = mod.IdempotentToolExecutor
compute_args_digest = mod.compute_args_digest


def test_reordered_json_keys_replay_once_and_conflict_on_amount_change() -> None:
    """Slide 5 sanity check: reordered keys replay once; altered amount raises conflict."""
    exec_mgr = IdempotentToolExecutor()
    ledger: list[int] = []

    def refund(args: Mapping[str, Any]) -> dict[str, Any]:
        amt = int(args["amount"])
        ledger.append(amt)
        return {"refunded": amt}

    o1 = exec_mgr.execute("idem-42", "refund_charge", {"charge_id": "C1", "amount": 500}, refund)
    o2 = exec_mgr.execute("idem-42", "refund_charge", {"amount": 500, "charge_id": "C1"}, refund)

    assert not o1.replayed and o1.result == {"refunded": 500}
    assert o2.replayed and o2.result == {"refunded": 500}
    assert ledger == [500]
    assert compute_args_digest("t", {"a": 1, "b": 2}) == compute_args_digest("t", {"b": 2, "a": 1})

    with pytest.raises(IdempotencyConflictError):
        exec_mgr.execute("idem-42", "refund_charge", {"charge_id": "C1", "amount": 900}, refund)
    assert ledger == [500]


def test_concurrent_calls_with_same_key_execute_side_effect_once() -> None:
    exec_mgr = IdempotentToolExecutor()
    executions = 0

    def slow_debit(args: Mapping[str, Any]) -> int:
        nonlocal executions
        time.sleep(0.03)
        executions += 1
        return int(args["cents"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(
                exec_mgr.execute,
                "k-concurrent",
                "debit",
                {"cents": 250, "acct": "A1"},
                slow_debit,
            )
            for _ in range(4)
        ]
        outcomes = [f.result() for f in futures]

    assert executions == 1
    assert sum(1 for o in outcomes if not o.replayed) == 1
    assert sum(1 for o in outcomes if o.replayed) == 3


def test_transient_failure_does_not_poison_key_for_retry() -> None:
    exec_mgr = IdempotentToolExecutor()
    attempts = 0

    def flaky(args: Mapping[str, Any]) -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("Transient network blip")
        return "committed"

    with pytest.raises(RuntimeError):
        exec_mgr.execute("k-retry", "charge", {"amount": 100}, flaky)

    retry_ok = exec_mgr.execute("k-retry", "charge", {"amount": 100}, flaky)
    assert not retry_ok.replayed
    assert retry_ok.result == "committed"
    assert attempts == 2
