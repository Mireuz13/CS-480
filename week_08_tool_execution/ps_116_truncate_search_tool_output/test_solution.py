"""Tests for #116 — Bounded Search Tool Output."""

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
    module_name = f"ps_116_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SearchMatch = mod.SearchMatch
format_bounded_search_output = mod.format_bounded_search_output


def test_round_robin_prevents_noisy_file_monopoly_and_respects_hard_limit() -> None:
    noisy = [SearchMatch("bundle.min.js", i + 1, f"import mod_{i}", score=1.0) for i in range(40)]
    target = [SearchMatch("auth.py", 12, "import jwt_verify", score=1.0)]
    out = format_bounded_search_output(noisy + target, max_chars=260)

    assert len(out.rendered) <= 260
    assert out.truncated is True
    assert out.omitted_count > 0
    assert "auth.py" in out.represented_files
    assert "bundle.min.js" in out.represented_files
    assert "truncated" in out.rendered


def test_untruncated_output_includes_all_matches_cleanly() -> None:
    matches = [SearchMatch("a.py", 1, "def foo():"), SearchMatch("b.py", 5, "def bar():")]
    out = format_bounded_search_output(matches, max_chars=500)
    assert not out.truncated
    assert out.omitted_count == 0
    assert out.included_count == 2
    assert "a.py:1:" in out.rendered and "b.py:5:" in out.rendered


def test_giant_minified_line_and_tiny_budget_never_exceed_max_chars() -> None:
    giant = [SearchMatch("min.js", 1, "x" * 2000), SearchMatch("c.py", 2, "ok")]
    out = format_bounded_search_output(giant, max_chars=70)
    assert len(out.rendered) <= 70
    assert out.truncated is True

    tiny = format_bounded_search_output(giant, max_chars=12)
    assert len(tiny.rendered) <= 12


def test_empty_matches_and_invalid_max_chars() -> None:
    res = format_bounded_search_output([], max_chars=100)
    assert res.included_count == 0 and not res.truncated
    with pytest.raises(ValueError):
        format_bounded_search_output([], max_chars=0)
    with pytest.raises(ValueError):
        format_bounded_search_output([], max_chars=True)
