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
    module_name = f"cs480_exam09_s3_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
StaleTokenError = mod.StaleTokenError
ties_merge_lora_pair = mod.ties_merge_lora_pair
safe_group_advantages = mod.safe_group_advantages
FencedLedger = mod.FencedLedger


def test_ties_lora_pair_avoids_cross_terms_and_sign_halving() -> None:
    base = np.zeros((2, 2))
    # Orthogonal experts: adapter1 sets (0,0)=2.0; adapter2 sets (1,1)=2.0
    a1, b1 = np.array([[1.0, 0.0]]), np.array([[2.0], [0.0]])
    a2, b2 = np.array([[0.0, 1.0]]), np.array([[0.0], [2.0]])
    merged = ties_merge_lora_pair(base, a1, b1, 1.0, a2, b2, 1.0, keep_ratio=0.5)
    # Must preserve orthogonal peaks and have zero off-diagonal B1@A2 cross leakage!
    assert merged[0, 1] == pytest.approx(0.0)
    assert merged[1, 0] == pytest.approx(0.0)
    assert merged[0, 0] == pytest.approx(2.0)
    assert merged[1, 1] == pytest.approx(2.0)


def test_safe_group_advantages_handles_zero_variance_group() -> None:
    advs = safe_group_advantages([1.0, 1.0, 1.0, 1.0])
    assert advs == [0.0, 0.0, 0.0, 0.0]

    varied = safe_group_advantages([0.0, 1.0])
    assert varied[0] < 0 and varied[1] > 0


def test_fenced_ledger_blocks_zombie_writes() -> None:
    ledger = FencedLedger()
    ledger.commit(5, "ckpt", "v5")
    ledger.commit(6, "ckpt", "v6")
    with pytest.raises(StaleTokenError):
        ledger.commit(5, "ckpt", "zombie")
    assert ledger.data["ckpt"] == "v6"
