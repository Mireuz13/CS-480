"""Tests for #109 — Minimal Directory Tree Diff Into Safe Ordered Edits."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_109_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TreeEditOp = mod.TreeEditOp
compute_minimal_tree_diff = mod.compute_minimal_tree_diff
apply_tree_diff = mod.apply_tree_diff


def test_slide5_minimal_diff_resolves_file_to_directory_conflict() -> None:
    """Slide 5 sanity check: exactly 3 safe ops keeping identical src/a.py untouched."""
    before = {"src/a.py": "v1", "src/b.py": "v1", "legacy": "txt"}
    after = {"src/a.py": "v1", "src/b.py": "v2", "legacy/run.py": "new"}

    ops = compute_minimal_tree_diff(before, after)
    assert ops == [
        TreeEditOp("delete_file", "legacy", None),
        TreeEditOp("update_file", "src/b.py", "v2"),
        TreeEditOp("create_file", "legacy/run.py", "new"),
    ]
    assert apply_tree_diff(before, ops) == after


def test_directory_to_file_reverse_conflict_is_safe() -> None:
    before = {"legacy/run.py": "old", "legacy/sub/x.txt": "x"}
    after = {"legacy": "single_file_now"}
    ops = compute_minimal_tree_diff(before, after)
    assert ops[-1] == TreeEditOp("create_file", "legacy", "single_file_now")
    assert apply_tree_diff(before, ops) == after


def test_identical_trees_produce_zero_edits() -> None:
    tree = {"a.py": "1", "b/c.py": "2"}
    assert compute_minimal_tree_diff(tree, tree) == []


def test_invalid_inputs_and_filesystem_conflicts_raise() -> None:
    with pytest.raises(ValueError):
        compute_minimal_tree_diff({"../escape.txt": "x"}, {})
    with pytest.raises(FileExistsError):
        apply_tree_diff({"legacy": "txt"}, [TreeEditOp("create_file", "legacy/run.py", "new")])
    with pytest.raises(IsADirectoryError):
        apply_tree_diff({"legacy/run.py": "old"}, [TreeEditOp("create_file", "legacy", "file")])
