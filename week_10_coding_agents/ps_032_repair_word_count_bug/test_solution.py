from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps032_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
word_count = mod.word_count
line_count = mod.line_count
sentence_count = mod.sentence_count
analyze_text = mod.analyze_text


def test_single_line_smoke() -> None:
    assert word_count("one two three four") == 4
    assert line_count("") == 0


def test_multiline_tabs_and_punctuation_not_merged() -> None:
    doc = "First line.\nSecond\tline!\nWell-known edge-case... right? ---"
    assert word_count(doc) == 7  # First, line, Second, line, Well-known, edge-case, right
    assert line_count(doc) == 3


def test_sentences_handle_abbreviations_versions_and_ellipses() -> None:
    doc = "Dr. Smith released v1.2.3 today... Is it fast? Yes!"
    assert sentence_count(doc) == 3
    stats = analyze_text(doc)
    assert stats.word_count == 11
    assert stats.unique_words == 11


def test_punctuation_only_has_zero_words_and_sentences() -> None:
    assert word_count("... --- !!!") == 0
    assert sentence_count("... --- !!!") == 0
