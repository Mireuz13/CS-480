"""Suite determinista pytest para alg_03: Colas de Prioridad y Top-K en Streams.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import builtins
import importlib.util
import os
import sys
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType
from typing import Any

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
StreamingTopK = mod.StreamingTopK
top_k_documents = mod.top_k_documents


def test_top_k_basic_and_single_pass_generator() -> None:
    stream = (
        item
        for item in [
            ("doc_1", 0.42),
            ("doc_2", 0.95),
            ("doc_3", 0.11),
            ("doc_4", 0.87),
            ("doc_5", 0.65),
        ]
    )
    assert top_k_documents(stream, 3) == [
        ("doc_2", 0.95),
        ("doc_4", 0.87),
        ("doc_5", 0.65),
    ]


def test_deterministic_tie_break_by_doc_id_ascending() -> None:
    # Llegan en orden inverso lexicográfico para exponer bugs clásicos de min-heap en tuplas.
    stream = [
        ("doc_z", 0.9),
        ("doc_m", 0.9),
        ("doc_b", 0.9),
        ("doc_a", 0.9),
        ("doc_k", 0.9),
    ]
    assert top_k_documents(stream, 2) == [
        ("doc_a", 0.9),
        ("doc_b", 0.9),
    ]


def test_streaming_incremental_top_does_not_mutate_heap() -> None:
    tracker = StreamingTopK(2)
    assert tracker.k == 2
    assert len(tracker) == 0
    assert tracker.top() == []

    tracker.push("d1", 0.5)
    tracker.push("d2", 0.3)
    assert len(tracker) == 2
    # Consultar top() dos veces seguidas no debe alterar el estado interno.
    assert tracker.top() == [("d1", 0.5), ("d2", 0.3)]
    assert tracker.top() == [("d1", 0.5), ("d2", 0.3)]

    tracker.push("d3", 0.8)
    tracker.push("d4", 0.5)
    # Empate entre d1 (0.5) y d4 (0.5) -> d1 gana por doc_id ascendente.
    assert tracker.top() == [("d3", 0.8), ("d1", 0.5)]


def test_k_zero_empty_stream_and_k_larger_than_n() -> None:
    assert top_k_documents([("a", 1.0), ("b", 2.0)], 0) == []
    assert top_k_documents([], 5) == []
    assert top_k_documents([("b", 1.0), ("a", 3.0)], 10) == [
        ("a", 3.0),
        ("b", 1.0),
    ]


def test_negative_scores_and_zero_scores() -> None:
    stream = [("d1", -10.0), ("d2", -0.5), ("d3", 0.0), ("d4", -0.5)]
    assert top_k_documents(stream, 3) == [
        ("d3", 0.0),
        ("d2", -0.5),
        ("d4", -0.5),
    ]


@pytest.mark.parametrize("bad_k", [-1, -50, False, True])
def test_invalid_k_raises_value_error(bad_k: int) -> None:
    with pytest.raises(ValueError):
        StreamingTopK(bad_k)


def test_invalid_doc_id_or_nan_score_raises_value_error() -> None:
    tracker = StreamingTopK(2)
    with pytest.raises(ValueError):
        tracker.push("", 1.0)
    with pytest.raises(ValueError):
        tracker.push("doc_1", float("nan"))
    with pytest.raises(ValueError):
        tracker.push("doc_1", True)  # type: ignore[arg-type]


def test_does_not_sort_entire_stream_on_large_input(monkeypatch: pytest.MonkeyPatch) -> None:
    real_sorted = builtins.sorted
    k = 5

    def guarded_sorted(iterable: Iterable[Any], *args: Any, **kwargs: Any) -> list[Any]:
        materialized = list(iterable)
        assert len(materialized) <= k, "No ordenes el stream completo; mantén un heap de tamaño <= k."
        return real_sorted(materialized, *args, **kwargs)

    monkeypatch.setattr(builtins, "sorted", guarded_sorted)

    large_stream = ((f"doc_{i:05d}", float((i * 37) % 10_000)) for i in range(20_000))
    result = top_k_documents(large_stream, k)
    assert len(result) == k
    assert result[0][1] == 9999.0
    assert result[0][0] == "doc_07027"
