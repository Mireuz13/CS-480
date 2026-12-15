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
    module_name = f"cs480_exam07_s3_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
PatchConflictError = mod.PatchConflictError
apply_unique_patch = mod.apply_unique_patch
robust_numeric_consensus = mod.robust_numeric_consensus


def test_patch_applies_unique_match_and_rejects_ambiguous_or_missing() -> None:
    src = "def alpha():\n    return 1\n\ndef beta():\n    return 1\n"
    patched = apply_unique_patch(src, "def alpha():\n    return 1", "def alpha():\n    return 10")
    assert "return 10" in patched
    assert "def beta():\n    return 1" in patched

    with pytest.raises(PatchConflictError):
        apply_unique_patch(src, "    return 1", "    return 2")
    with pytest.raises(PatchConflictError):
        apply_unique_patch(src, "def gamma(): pass", "x")
    with pytest.raises(PatchConflictError):
        apply_unique_patch(src, "", "x")


def test_robust_numeric_consensus_ignores_extreme_faulty_outlier() -> None:
    # Mean of all = 2008.0; true consensus discarding faulty 9999.0 is 10.25!
    val = robust_numeric_consensus([10.0, 10.5, 9.8, 10.7, 9999.0])
    assert 9.8 <= val <= 10.7

    val_same = robust_numeric_consensus([50.0, 50.0, 50.0, -5000.0])
    assert val_same == pytest.approx(50.0)
