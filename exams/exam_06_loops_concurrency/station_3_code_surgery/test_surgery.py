"""Tests for Exam 06 Station 3 — Concurrency, Idempotency, Budget & State Graph Surgery."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"exam_06_s3_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
StepEstimate = mod.StepEstimate
safe_workspace_file = mod.safe_workspace_file
IdempotentRunner = mod.IdempotentRunner
execute_budgeted_steps = mod.execute_budgeted_steps
ThreadStateGraph = mod.ThreadStateGraph


def test_workspace_blocks_traversal_sibling_prefix_and_symlinks(tmp_path: Path) -> None:
    ws = tmp_path / "work"
    ws.mkdir()
    sib = tmp_path / "work_secret"
    sib.mkdir()
    (sib / "key.txt").write_text("SECRET", encoding="utf-8")
    outside = tmp_path / "etc.txt"
    outside.write_text("OUT", encoding="utf-8")
    (ws / "link_out").symlink_to(outside)

    safe_ok = safe_workspace_file(ws, "sub/../sub/file.txt")
    assert safe_ok == (ws / "sub" / "file.txt").resolve()

    with pytest.raises(PermissionError):
        safe_workspace_file(ws, "../work_secret/key.txt")
    with pytest.raises(PermissionError):
        safe_workspace_file(ws, "link_out")


def test_idempotent_runner_ignores_key_order_and_rejects_mismatched_payload() -> None:
    mgr = IdempotentRunner()
    calls = 0

    def charge(args: Mapping[str, Any]) -> int:
        nonlocal calls
        calls += 1
        return int(args["amount"])

    rep1, res1 = mgr.run("k-1", "refund", {"id": "C1", "amount": 500}, charge)
    rep2, res2 = mgr.run("k-1", "refund", {"amount": 500, "id": "C1"}, charge)
    assert not rep1 and rep2 and res1 == 500 and res2 == 500 and calls == 1

    with pytest.raises(ValueError):
        mgr.run("k-1", "refund", {"id": "C1", "amount": 900}, charge)
    assert calls == 1


def test_budget_stops_preflight_without_exceeding_max_budget() -> None:
    steps = [
        StepEstimate(est_cost_usd=0.020, actual_cost_usd=0.036, finished=False, reply="1"),
        StepEstimate(est_cost_usd=0.018, actual_cost_usd=0.020, finished=True, reply="2"),
    ]
    reason, count, spent = execute_budgeted_steps(steps, max_budget_usd=0.050)
    assert reason == "budget_exceeded"
    assert count == 1
    assert math.isclose(spent, 0.036, rel_tol=1e-9)
    assert spent <= 0.050


def test_state_graph_persists_additive_history_per_thread_id() -> None:
    graph = ThreadStateGraph()
    h1 = graph.invoke("sess-99", "Soy Ana")
    assert len(h1) == 2

    h2 = graph.invoke("sess-99", "¿Cómo me llamo?")
    assert len(h2) == 4
    assert [m["role"] for m in h2] == ["user", "assistant", "user", "assistant"]
    assert h2[0]["content"] == "Soy Ana"

    # Thread isolation check
    h_bob = graph.invoke("sess-bob", "Hola")
    assert len(h_bob) == 2
