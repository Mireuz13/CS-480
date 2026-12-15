from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps046_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
LoopStep = mod.LoopStep
detect_stuck_loop = mod.detect_stuck_loop


def test_healthy_exploration_with_different_args_not_flagged() -> None:
    steps = [
        LoopStep("read_file", {"path": "a.py"}, "ok", "obs_a"),
        LoopStep("read_file", {"path": "b.py"}, "ok", "obs_b"),
        LoopStep("read_file", {"path": "c.py"}, "ok", "obs_c"),
        LoopStep("read_file", {"path": "d.py"}, "ok", "obs_d"),
    ]
    res = detect_stuck_loop(steps, repeat_threshold=3)
    assert res.stuck is False
    assert res.pattern == "none"


def test_detects_identical_repeat_periodic_cycle_and_error_streak() -> None:
    ident = [LoopStep("search", {"q": "missing"}, "ok", "0 results")] * 3
    r1 = detect_stuck_loop(ident, repeat_threshold=3)
    assert r1.stuck is True and r1.pattern == "identical_repeat" and r1.cycle_period == 1

    osc = [
        LoopStep("read_file", {"path": "x.py"}, "ok", "v1"),
        LoopStep("run_tests", {"target": "x"}, "error", "AssertionError"),
        LoopStep("read_file", {"path": "x.py"}, "ok", "v1"),
        LoopStep("run_tests", {"target": "x"}, "error", "AssertionError"),
    ]
    r2 = detect_stuck_loop(osc, max_cycle_period=3)
    assert r2.stuck is True and r2.pattern == "periodic_cycle" and r2.cycle_period == 2

    err_spin = [
        LoopStep("query_sql", {"page": 1}, "error", "PermissionDenied"),
        LoopStep("query_sql", {"page": 2}, "error", "PermissionDenied"),
        LoopStep("query_sql", {"page": 3}, "error", "PermissionDenied"),
    ]
    r3 = detect_stuck_loop(err_spin, error_streak_threshold=3)
    assert r3.stuck is True and r3.pattern == "error_streak"


def test_validation() -> None:
    with pytest.raises(ValueError):
        detect_stuck_loop([], repeat_threshold=1)
