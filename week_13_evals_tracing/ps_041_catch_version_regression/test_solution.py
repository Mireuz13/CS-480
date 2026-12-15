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
    module_name = f"cs480_ps041_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
EvalOutcome = mod.EvalOutcome
compare_eval_versions = mod.compare_eval_versions


def test_catches_masked_critical_regression_despite_higher_mean() -> None:
    # Mean improves from 0.70 -> 0.80, yet a critical billing case flips PASS -> FAIL!
    base = [
        EvalOutcome("b1", "billing", 1.0, True, critical=True),
        EvalOutcome("g1", "general", 0.4, False, critical=False),
    ]
    cand = [
        EvalOutcome("b1", "billing", 0.6, False, critical=True),
        EvalOutcome("g1", "general", 1.0, True, critical=False),
    ]
    report = compare_eval_versions(base, cand, max_overall_drop=0.05, max_slice_drop=0.5)
    assert report.overall_score_delta == pytest.approx(0.1)
    assert report.gate_passed is False
    assert report.regressed_ids == ["b1"]
    assert report.critical_regressed_ids == ["b1"]
    assert report.improved_ids == ["g1"]


def test_catches_slice_drop_and_allows_clean_promotion() -> None:
    base = [
        EvalOutcome("a1", "auth", 1.0, True),
        EvalOutcome("a2", "auth", 1.0, True),
        EvalOutcome("c1", "chat", 0.6, False),
        EvalOutcome("c2", "chat", 0.6, False),
    ]
    cand_bad_slice = [
        EvalOutcome("a1", "auth", 0.7, False),
        EvalOutcome("a2", "auth", 1.0, True),
        EvalOutcome("c1", "chat", 0.9, True),
        EvalOutcome("c2", "chat", 0.9, True),
    ]
    rep = compare_eval_versions(base, cand_bad_slice, max_slice_drop=0.05)
    assert rep.gate_passed is False
    assert rep.slice_score_deltas["auth"] == pytest.approx(-0.15)

    cand_good = [
        EvalOutcome("a1", "auth", 1.0, True),
        EvalOutcome("a2", "auth", 1.0, True),
        EvalOutcome("c1", "chat", 0.9, True),
        EvalOutcome("c2", "chat", 0.9, True),
    ]
    ok = compare_eval_versions(base, cand_good)
    assert ok.gate_passed is True
    assert ok.improved_ids == ["c1", "c2"]


def test_mismatched_case_sets_raise() -> None:
    with pytest.raises(ValueError):
        compare_eval_versions([EvalOutcome("x", "cat", 1.0, True)], [EvalOutcome("y", "cat", 1.0, True)])
