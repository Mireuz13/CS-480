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
    module_name = f"cs480_ps106_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
EditError = mod.EditError
TextEdit = mod.TextEdit
apply_edit = mod.apply_edit
apply_edits_atomic = mod.apply_edits_atomic


def test_unique_match_and_crlf_preservation() -> None:
    src = "def a():\r\n    return 1\r\n\r\ndef b():\r\n    return 2\r\n"
    res = apply_edit(src, TextEdit("def a():\n    return 1", "def a():\n    return 10"))
    assert res.replacements_made == 1
    assert res.used_whitespace_fallback is False
    assert res.updated_text == "def a():\r\n    return 10\r\n\r\ndef b():\r\n    return 2\r\n"


def test_rejects_ambiguous_unless_replace_all_true() -> None:
    src = "x = compute()\ny = compute()\n"
    with pytest.raises(EditError):
        apply_edit(src, TextEdit("compute()", "fast_compute()"))

    res = apply_edit(src, TextEdit("compute()", "fast_compute()", replace_all=True))
    assert res.replacements_made == 2
    assert res.updated_text == "x = fast_compute()\ny = fast_compute()\n"


def test_trailing_whitespace_fallback_succeeds_safely() -> None:
    src = "def greet():   \n    return 'hi'\t\n"
    res = apply_edit(src, TextEdit("def greet():\n    return 'hi'", "def greet():\n    return 'hello'"))
    assert res.used_whitespace_fallback is True
    assert "return 'hello'" in res.updated_text


def test_atomic_batch_rolls_back_all_changes_on_failure(tmp_path: Path) -> None:
    target = tmp_path / "service.py"
    original = "def step_one():\r\n    return 1\r\n\r\ndef step_two():\r\n    return 2\r\n"
    target.write_bytes(original.encode("utf-8"))

    edits = [
        TextEdit("return 1", "return 100"),
        TextEdit("nonexistent_line()", "boom()"),
    ]
    with pytest.raises(EditError):
        apply_edits_atomic(target, edits)

    assert target.read_bytes().decode("utf-8") == original


def test_empty_old_text_rejected() -> None:
    with pytest.raises(EditError):
        apply_edit("abc", TextEdit("", "xyz"))
