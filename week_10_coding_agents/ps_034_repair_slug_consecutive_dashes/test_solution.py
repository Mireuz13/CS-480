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
    module_name = f"cs480_ps034_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
slugify = mod.slugify
unique_slug = mod.unique_slug


def test_basic_ascii_smoke() -> None:
    assert slugify("hello world") == "hello-world"


def test_collapses_consecutive_dashes_and_strips_edges() -> None:
    assert slugify("  Agent -- Loop (v2)!  ") == "agent-loop-v2"
    assert slugify("What's New: AI & Code --- 2026?") == "whats-new-ai-code-2026"
    assert "--" not in slugify("A   :::   B")


def test_unicode_folding_and_clean_truncation() -> None:
    assert slugify("Café & Crêpes!") == "cafe-crepes"
    # Cutting inside separator must not leave trailing '-'
    assert slugify("hello world again", max_length=6) == "hello"
    assert slugify("hello world", max_length=8) == "hello-wo"


def test_unique_slug_collision_suffix() -> None:
    used = {"agent-loop", "agent-loop-2"}
    assert unique_slug("Agent -- Loop!", used) == "agent-loop-3"
    assert slugify("!!!") == ""
    with pytest.raises(ValueError):
        slugify("test", max_length=0)
