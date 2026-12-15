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
    module_name = f"cs480_lab16_01_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
LoRALinear = mod.LoRALinear


def test_zero_init_b_matches_base_linear_at_step_zero() -> None:
    rng = np.random.default_rng(0)
    w = rng.normal(size=(8, 12))
    b = rng.normal(size=(8,))
    x = rng.normal(size=(5, 12))
    layer = LoRALinear(w, rank=2, alpha=4.0, bias=b, seed=1)
    assert layer.trainable_parameter_count() == (2 * 12 + 8 * 2)
    np.testing.assert_allclose(layer.forward(x), x @ w.T + b, atol=1e-12)


def test_gradients_match_finite_differences_and_freeze_base_weight() -> None:
    rng = np.random.default_rng(1)
    w_init = rng.normal(size=(6, 10))
    layer = LoRALinear(w_init, rank=3, alpha=6.0, seed=2)
    # Give B small nonzero values so both A and B gradients are active simultaneously
    layer.lora_b = rng.normal(0.0, 0.2, size=layer.lora_b.shape)
    x = rng.normal(size=(4, 10))
    target = rng.normal(size=(4, 6))

    pred = layer.forward(x)
    grad_out = pred - target  # L = 0.5 * sum((pred - target)^2)
    grads = layer.backward(x, grad_out)

    eps = 1e-6
    for i, j in [(0, 1), (2, 7)]:
        orig = layer.lora_a[i, j]
        layer.lora_a[i, j] = orig + eps
        lp = 0.5 * np.sum((layer.forward(x) - target) ** 2)
        layer.lora_a[i, j] = orig - eps
        lm = 0.5 * np.sum((layer.forward(x) - target) ** 2)
        layer.lora_a[i, j] = orig
        assert grads.grad_lora_a[i, j] == pytest.approx((lp - lm) / (2 * eps), abs=1e-5)

    for i, j in [(0, 0), (4, 2)]:
        orig = layer.lora_b[i, j]
        layer.lora_b[i, j] = orig + eps
        lp = 0.5 * np.sum((layer.forward(x) - target) ** 2)
        layer.lora_b[i, j] = orig - eps
        lm = 0.5 * np.sum((layer.forward(x) - target) ** 2)
        layer.lora_b[i, j] = orig
        assert grads.grad_lora_b[i, j] == pytest.approx((lp - lm) / (2 * eps), abs=1e-5)

    # Optimize for 35 steps with stable step size and verify loss drops cleanly while W stays frozen!
    initial_loss = 0.5 * float(np.sum((layer.forward(x) - target) ** 2))
    for _ in range(35):
        p = layer.forward(x)
        g = layer.backward(x, p - target)
        layer.step(g, lr=0.005)
    final_loss = 0.5 * float(np.sum((layer.forward(x) - target) ** 2))
    assert final_loss < initial_loss * 0.5
    np.testing.assert_array_equal(layer.base_weight, w_init)


def test_idempotent_merge_and_unmerge_preserve_exact_outputs() -> None:
    rng = np.random.default_rng(3)
    w_init = rng.normal(size=(5, 7))
    layer = LoRALinear(w_init, rank=2, alpha=4.0, seed=4)
    layer.lora_b = rng.normal(0.0, 0.3, size=layer.lora_b.shape)
    x = rng.normal(size=(3, 7))

    unmerged_out = layer.forward(x)
    layer.merge_weights()
    layer.merge_weights()  # Idempotent guard must prevent double scaling!
    assert layer.merged is True
    np.testing.assert_allclose(layer.forward(x), unmerged_out, atol=1e-10)

    layer.unmerge_weights()
    layer.unmerge_weights()
    assert layer.merged is False
    np.testing.assert_allclose(layer.base_weight, w_init, atol=1e-10)
    np.testing.assert_allclose(layer.forward(x), unmerged_out, atol=1e-10)
