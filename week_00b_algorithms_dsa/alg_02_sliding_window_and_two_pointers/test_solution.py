"""Suite determinista pytest para alg_02: Ventana Deslizante y Dos Punteros.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
import time
from pathlib import Path
from types import ModuleType

import pytest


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
chunk_tokens_with_overlap = mod.chunk_tokens_with_overlap
longest_subarray_within_budget = mod.longest_subarray_within_budget


def test_chunk_tokens_standard_overlap_and_exact_fit() -> None:
    tokens = ["t0", "t1", "t2", "t3", "t4"]
    assert chunk_tokens_with_overlap(tokens, window_size=3, overlap=1) == [
        ["t0", "t1", "t2"],
        ["t2", "t3", "t4"],
    ]
    assert chunk_tokens_with_overlap(tokens, window_size=4, overlap=2) == [
        ["t0", "t1", "t2", "t3"],
        ["t2", "t3", "t4"],
    ]


def test_chunk_tokens_partial_tail_and_zero_overlap() -> None:
    tokens = ["a", "b", "c", "d"]
    assert chunk_tokens_with_overlap(tokens, window_size=3, overlap=1) == [
        ["a", "b", "c"],
        ["c", "d"],
    ]
    assert chunk_tokens_with_overlap(tokens, window_size=3, overlap=0) == [
        ["a", "b", "c"],
        ["d"],
    ]


def test_chunk_tokens_empty_and_smaller_than_window() -> None:
    assert chunk_tokens_with_overlap([], window_size=4, overlap=1) == []
    assert chunk_tokens_with_overlap(("x", "y"), window_size=5, overlap=2) == [["x", "y"]]


@pytest.mark.parametrize(
    ("window_size", "overlap"),
    [
        (0, 0),
        (-3, 0),
        (3, -1),
        (3, 3),
        (3, 5),
        (True, 0),
        (3, True),
    ],
)
def test_chunk_tokens_invalid_parameters_raise_value_error(window_size: int, overlap: int) -> None:
    with pytest.raises(ValueError):
        chunk_tokens_with_overlap(["a", "b", "c"], window_size=window_size, overlap=overlap)


def test_longest_subarray_within_budget_standard_cases() -> None:
    costs = [10, 2, 2, 1, 5]
    assert longest_subarray_within_budget(costs, 5) == (1, 4)

    costs2 = [3, 1, 2, 1, 4]
    assert longest_subarray_within_budget(costs2, 4) == (1, 4)


def test_longest_subarray_tie_breaks_leftmost_and_handles_zeros() -> None:
    # Tres ventanas de longitud 2 con suma <= 3: (0,2), (1,3), (2,4) -> gana la izquierda (0,2).
    assert longest_subarray_within_budget([1, 2, 1, 2], 3) == (0, 2)
    # Con presupuesto 0, los elementos de costo 0 sí forman ventana válida.
    assert longest_subarray_within_budget([5, 0, 0, 0, 5], 0) == (1, 4)


def test_longest_subarray_empty_or_all_exceed_budget_returns_none() -> None:
    assert longest_subarray_within_budget([], 10) is None
    assert longest_subarray_within_budget([6, 7, 8], 5) is None


@pytest.mark.parametrize(
    ("costs", "budget"),
    [
        ([1, 2, 3], -1),
        ([1, -2, 3], 5),
        ([1, 2], False),
        ([True, 1], 5),
    ],
)
def test_longest_subarray_invalid_inputs_raise_value_error(costs: list[int], budget: int) -> None:
    with pytest.raises(ValueError):
        longest_subarray_within_budget(costs, budget)


def test_longest_subarray_linear_time_on_large_sequence() -> None:
    # 50,000 elementos deben ejecutarse en milisegundos con O(N), muy por debajo de 1s.
    costs = [1] * 50_000
    costs[25_000] = 10_000
    start = time.perf_counter()
    res = longest_subarray_within_budget(costs, 500)
    elapsed = time.perf_counter() - start
    assert res == (0, 500)
    assert elapsed < 1.0
