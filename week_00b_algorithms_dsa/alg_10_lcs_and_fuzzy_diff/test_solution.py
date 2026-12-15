"""Suite determinista pytest para alg_10: LCS, Levenshtein y Parches Tolerantes a Drift.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from types import ModuleType

import pytest


def _is_subsequence(sub: Sequence[object], seq: Iterable[object]) -> bool:
    it = iter(seq)
    return all(item in it for item in sub)


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
lcs_length_and_sequence = mod.lcs_length_and_sequence
levenshtein_distance = mod.levenshtein_distance
apply_fuzzy_patch = mod.apply_fuzzy_patch


def test_lcs_strings_and_lists_and_empty_cases() -> None:
    length, seq = lcs_length_and_sequence("AGGTAB", "GXTXAYB")
    assert length == 4
    assert seq == ["G", "T", "A", "B"]

    lines_a = ["import os", "def run():", "    x = 1", "    return x"]
    lines_b = ["import sys", "def run():", "    y = 2", "    return x"]
    line_len, line_seq = lcs_length_and_sequence(lines_a, lines_b)
    assert line_len == 2
    assert line_seq == ["def run():", "    return x"]

    assert lcs_length_and_sequence("", "abc") == (0, [])
    assert lcs_length_and_sequence([1, 2, 3], []) == (0, [])


def test_lcs_invariant_on_multiple_ties() -> None:
    a = "ABCBDAB"
    b = "BDCABA"
    length, seq = lcs_length_and_sequence(a, b)
    assert length == 4
    assert len(seq) == 4
    assert _is_subsequence(seq, a)
    assert _is_subsequence(seq, b)


@pytest.mark.parametrize(
    ("s1", "s2", "expected"),
    [
        ("", "", 0),
        ("", "abc", 3),
        ("abc", "", 3),
        ("same", "same", 0),
        ("kitten", "sitting", 3),
        ("flaw", "lawn", 2),
        (["a", "b", "c"], ["a", "x", "c", "d"], 2),
    ],
)
def test_levenshtein_distance_canonical_cases(
    s1: str | list[str],
    s2: str | list[str],
    expected: int,
) -> None:
    assert levenshtein_distance(s1, s2) == expected
    assert levenshtein_distance(s2, s1) == expected


def test_apply_fuzzy_patch_exact_match_and_no_input_mutation() -> None:
    original = [
        "def alpha():",
        "    return 1",
        "",
        "def beta():",
        "    return 2",
    ]
    snapshot = list(original)
    patched = apply_fuzzy_patch(
        original,
        target_block=["def beta():", "    return 2"],
        replacement_block=["def beta():", "    return 42"],
        max_distance=0,
    )
    assert patched == [
        "def alpha():",
        "    return 1",
        "",
        "def beta():",
        "    return 42",
    ]
    assert original == snapshot


def test_apply_fuzzy_patch_tolerates_character_and_line_drift() -> None:
    # Drift: comentario extra corto y cambio menor de nombre/valor en el cuerpo.
    lines = [
        "class Client:",
        "    def fetch(self, url):",
        "        # ok",
        "        return get(url, timeout=5)",
        "    def close(self):",
        "        pass",
    ]
    target = [
        "    def fetch(self, url):",
        "        return get(url, timeout=3)",
    ]
    # Diferencia real: "\n        # ok" (13 chars) + "5"->"3" (1 char) = 14 edits.
    patched = apply_fuzzy_patch(
        lines,
        target_block=target,
        replacement_block=["    def fetch(self, url):", "        return get(url, timeout=30)"],
        max_distance=15,
    )
    assert patched == [
        "class Client:",
        "    def fetch(self, url):",
        "        return get(url, timeout=30)",
        "    def close(self):",
        "        pass",
    ]


def test_apply_fuzzy_patch_supports_deletion_with_empty_replacement() -> None:
    lines = ["line1", "debug_tmp()", "line2"]
    patched = apply_fuzzy_patch(
        lines,
        target_block=["debug_temp()"],
        replacement_block=[],
        max_distance=2,
    )
    assert patched == ["line1", "line2"]


def test_apply_fuzzy_patch_rejects_when_exceeding_max_distance() -> None:
    lines = ["def add(a, b):", "    return a + b"]
    with pytest.raises(ValueError):
        apply_fuzzy_patch(
            lines,
            target_block=["def mul(x, y):", "    return x * y"],
            replacement_block=["pass"],
            max_distance=3,
        )


def test_apply_fuzzy_patch_rejects_ambiguous_tied_matches() -> None:
    lines = [
        "def f_one():",
        "    return x + 1",
        "def f_two():",
        "    return x + 1",
    ]
    with pytest.raises(ValueError, match="(?i)ambigu"):
        apply_fuzzy_patch(
            lines,
            target_block=["    return x + 2"],
            replacement_block=["    return x + 99"],
            max_distance=2,
        )


def test_apply_fuzzy_patch_rejects_invalid_arguments() -> None:
    with pytest.raises(ValueError):
        apply_fuzzy_patch(["a"], ["a"], ["b"], max_distance=-1)
    with pytest.raises(ValueError):
        apply_fuzzy_patch(["a"], [], ["b"], max_distance=1)
    with pytest.raises(ValueError):
        apply_fuzzy_patch([], ["a"], ["b"], max_distance=1)
