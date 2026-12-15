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
    module_name = f"cs480_lab16_03_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
quantize_nf4_blockwise = mod.quantize_nf4_blockwise
dequantize_nf4_blockwise = mod.dequantize_nf4_blockwise
train_and_eval_qlora = mod.train_and_eval_qlora


def test_blockwise_nf4_quantization_compresses_and_isolates_outliers() -> None:
    rng = np.random.default_rng(10)
    w = rng.normal(0.0, 0.2, size=(32, 32))
    # Inject a huge outlier in block 0; block 2+ must stay accurate!
    w[0, 0] = 15.0
    q = quantize_nf4_blockwise(w, block_size=16, double_quant=True)
    rec = dequantize_nf4_blockwise(q)

    assert q.storage_bytes() < (w.size * 4) * 0.25
    assert rec.shape == w.shape
    # Distant unaffected rows reconstruct with very small quantile error
    assert float(np.mean(np.abs(rec[4:] - w[4:]))) < 0.04


def test_qlora_training_improves_eval_and_passes_gate() -> None:
    rng = np.random.default_rng(11)
    base_w = rng.normal(0.0, 0.3, size=(16, 16))
    # True target shifts base output by a learnable rank-2 adaptation
    true_delta = rng.normal(0.0, 0.4, size=(16, 2)) @ rng.normal(0.0, 0.4, size=(2, 16))
    target_w = base_w + true_delta

    train_x = rng.normal(size=(40, 16))
    train_y = train_x @ target_w.T
    eval_x = rng.normal(size=(12, 16))
    eval_y = eval_x @ target_w.T

    report = train_and_eval_qlora(
        base_w,
        train_x,
        train_y,
        eval_x,
        eval_y,
        critical_eval_indices=(0, 1),
        rank=4,
        alpha=8.0,
        steps=250,
        lr=0.35,
        block_size=16,
    )
    assert report.compression_ratio_vs_fp32 > 4.0
    assert report.tuned_mse < report.base_mse * 0.25
    assert report.critical_regression is False
    assert report.gate_passed is True


def test_validation() -> None:
    with pytest.raises(ValueError):
        quantize_nf4_blockwise(np.zeros((4,)), block_size=4)
