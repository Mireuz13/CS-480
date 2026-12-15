from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_lab18_01_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
lora_to_delta_weight = mod.lora_to_delta_weight
linear_task_merge = mod.linear_task_merge
dare_sparsify = mod.dare_sparsify
ties_merge_vectors = mod.ties_merge_vectors


def test_lora_reconstruction_avoids_naive_ab_cross_terms() -> None:
    rng = np.random.default_rng(1)
    base = np.zeros((4, 6))
    a1, b1 = rng.normal(size=(2, 6)), rng.normal(size=(4, 2))
    a2, b2 = rng.normal(size=(2, 6)), rng.normal(size=(4, 2))

    dw1 = lora_to_delta_weight(a1, b1, alpha=4.0)
    dw2 = lora_to_delta_weight(a2, b2, alpha=4.0)
    merged = linear_task_merge(base, [dw1, dw2], [0.5, 0.5])
    # Must NOT equal buggy (0.5*B1 + 0.5*B2) @ (0.5*A1 + 0.5*A2)!
    naive_wrong = ((b1 + b2) * 0.5) @ ((a1 + a2) * 0.5) * 2.0
    assert not np.allclose(merged, naive_wrong)
    np.testing.assert_allclose(merged, 0.5 * dw1 + 0.5 * dw2)


def test_dare_preserves_unbiased_expectation_in_large_matrix() -> None:
    vec = np.ones((200, 200), dtype=np.float64) * 0.5
    sparse = dare_sparsify(vec, drop_rate=0.8, seed=99)
    zero_frac = float(np.mean(sparse == 0.0))
    assert 0.78 <= zero_frac <= 0.82
    assert float(np.mean(sparse)) == pytest.approx(0.5, abs=0.03)


def test_ties_eliminates_noise_and_resolves_sign_conflicts_without_zero_div() -> None:
    t1 = np.array([[0.8, -0.05, 0.0], [0.9, 0.02, 0.0]])
    t2 = np.array([[0.4, 0.01, 0.0], [0.02, -0.9, 0.0]])
    t3 = np.array([[-0.3, 0.02, 0.0], [0.01, -0.5, 0.0]])

    merged = ties_merge_vectors([t1, t2, t3], keep_ratio=0.5, scaling=1.0)
    assert not np.any(np.isnan(merged))
    # Coordinate (0, 0): sign=+ -> mean of (0.8, 0.4) = 0.60, ignoring -0.3 conflict!
    assert merged[0, 0] == pytest.approx(0.60)
    # Coordinate (0, 2): all zero -> cleanly stays 0.0
    assert merged[0, 2] == pytest.approx(0.0)


def test_validation() -> None:
    with pytest.raises(ValueError):
        dare_sparsify(np.ones((2, 2)), drop_rate=1.0)
    with pytest.raises(ValueError):
        ties_merge_vectors([])
