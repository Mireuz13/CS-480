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
    module_name = f"cs480_lab18_02_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
extract_steering_vector = mod.extract_steering_vector
SteerableResidualModel = mod.SteerableResidualModel
evaluate_alpha_sweep = mod.evaluate_alpha_sweep


def test_steering_vector_and_leak_free_context_hook() -> None:
    model = SteerableResidualModel(hidden_dim=6, num_classes=3, seed=5)
    # Build vector aligned directly with target class 2 head direction so steering clearly boosts class 2
    target_dir = model.head[:, 2].copy()
    pos_acts = np.tile(target_dir, (6, 1)) + 0.05
    neg_acts = np.zeros((6, 6))
    vec = extract_steering_vector(pos_acts, neg_acts, normalize=True)
    assert float(np.linalg.norm(vec)) == pytest.approx(1.0)

    x = np.random.default_rng(1).normal(size=(8, 6))
    baseline = model.forward(x)

    with model.steering_hook(layer_index=1, steering_vec=vec, alpha=3.0):
        steered = model.forward(x)
        assert float(np.mean(steered[:, 2])) > float(np.mean(baseline[:, 2])) + 0.5

    # Leaving block must restore exact unsteered output (zero hook leak!)
    after = model.forward(x)
    np.testing.assert_allclose(after, baseline, atol=1e-12)

    # Exception inside block must STILL remove hook cleanly
    with pytest.raises(RuntimeError), model.steering_hook(layer_index=0, steering_vec=vec, alpha=2.0):
        raise RuntimeError("mid-inference error")
    np.testing.assert_allclose(model.forward(x), baseline, atol=1e-12)


def test_alpha_sweep_monotonically_shifts_behavior() -> None:
    model = SteerableResidualModel(hidden_dim=6, num_classes=3, seed=9)
    vec = extract_steering_vector(
        np.tile(model.head[:, 2], (4, 1)),
        np.zeros((4, 6)),
        normalize=True,
    )
    probes = np.zeros((10, 6))
    sweep = evaluate_alpha_sweep(model, probes, vec, layer_index=1, target_class_index=2, alphas=(0.0, 2.0, 5.0))
    assert sweep[-1].target_behavior_rate >= sweep[0].target_behavior_rate
    assert sweep[0].coherence_retention == pytest.approx(1.0)
