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
    module_name = f"cs480_ps111_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
cohens_kappa = mod.cohens_kappa
calibrate_binary_judge = mod.calibrate_binary_judge
find_optimal_threshold = mod.find_optimal_threshold
compute_scale_calibration = mod.compute_scale_calibration


def test_kappa_exposes_always_pass_paradox_on_imbalanced_set() -> None:
    human = [True] * 8 + [False] * 2
    always_pass_judge = [True] * 10
    assert cohens_kappa(human, always_pass_judge) == pytest.approx(0.0)


def test_leniency_bias_fixed_by_optimal_threshold_calibration() -> None:
    human_pass = [False, False, False, True, True, True]
    # Lenient judge gives 4.0 even to bad answers and 4.8 to good answers!
    judge_scores = [3.8, 4.0, 4.1, 4.6, 4.8, 5.0]

    uncalibrated = calibrate_binary_judge(human_pass, judge_scores, threshold=4.0)
    assert uncalibrated.fail_recall < 0.5  # lets 2 of 3 failures slip!

    best_thr, best_kappa = find_optimal_threshold(human_pass, judge_scores, candidates=[3.5, 4.0, 4.3, 4.5, 4.9])
    assert best_kappa == pytest.approx(1.0)
    assert 4.2 <= best_thr <= 4.6

    calibrated = calibrate_binary_judge(human_pass, judge_scores, threshold=best_thr)
    assert calibrated.fail_recall == pytest.approx(1.0)
    assert calibrated.fail_precision == pytest.approx(1.0)


def test_scale_calibration_bias_mae_and_pearson() -> None:
    human = [1.0, 2.0, 3.0, 4.0, 5.0]
    judge = [2.0, 3.0, 4.0, 5.0, 6.0]
    stats = compute_scale_calibration(human, judge)
    assert stats.mean_bias == pytest.approx(1.0)
    assert stats.mae == pytest.approx(1.0)
    assert stats.pearson_r == pytest.approx(1.0)


def test_empty_or_mismatched_raises() -> None:
    with pytest.raises(ValueError):
        cohens_kappa([], [])
    with pytest.raises(ValueError):
        calibrate_binary_judge([True], [4.0, 5.0])
