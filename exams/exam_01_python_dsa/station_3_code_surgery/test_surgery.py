"""Suite determinista pytest para Estación 3 — Cirugía de Código (exam_01_python_dsa).

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import random
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"exam_01_station_3_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TextSpan = mod.TextSpan
merge_overlapping_spans = mod.merge_overlapping_spans


def test_smoke_empty_and_single_span() -> None:
    assert merge_overlapping_spans([]) == []
    single = [TextSpan("doc_1", 4, 12, 0.85)]
    assert merge_overlapping_spans(single) == single


def test_smoke_basic_overlap_with_increasing_end_and_score() -> None:
    spans = [
        TextSpan("doc_1", 0, 10, 0.5),
        TextSpan("doc_1", 5, 15, 0.9),
    ]
    assert merge_overlapping_spans(spans) == [TextSpan("doc_1", 0, 15, 0.9)]


def test_text_span_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        TextSpan("", 0, 5, 0.5)
    with pytest.raises(ValueError):
        TextSpan("doc_1", -1, 5, 0.5)
    with pytest.raises(ValueError):
        TextSpan("doc_1", 5, 5, 0.5)
    with pytest.raises(ValueError):
        TextSpan("doc_1", 6, 3, 0.5)
    with pytest.raises(ValueError):
        TextSpan("doc_1", 0, 5, float("nan"))
    with pytest.raises(ValueError):
        TextSpan("doc_1", 0, 5, float("inf"))


def test_interleaved_documents_merge_independently_without_crossing() -> None:
    spans = [
        TextSpan("doc_a", 0, 10, 0.4),
        TextSpan("doc_b", 2, 8, 0.95),
        TextSpan("doc_a", 6, 14, 0.8),
        TextSpan("doc_b", 8, 12, 0.6),
    ]
    assert merge_overlapping_spans(spans) == [
        TextSpan("doc_b", 2, 12, 0.95),
        TextSpan("doc_a", 0, 14, 0.8),
    ]


def test_touching_adjacent_half_open_spans_merge() -> None:
    spans = [
        TextSpan("doc_1", 10, 20, 0.6),
        TextSpan("doc_1", 0, 10, 0.8),
        TextSpan("doc_1", 20, 25, 0.3),
    ]
    assert merge_overlapping_spans(spans) == [TextSpan("doc_1", 0, 25, 0.8)]


def test_contained_nested_spans_preserve_outer_end_and_peak_score() -> None:
    spans = [
        TextSpan("doc_1", 0, 50, 0.9),
        TextSpan("doc_1", 10, 20, 0.3),
        TextSpan("doc_1", 25, 35, 0.7),
    ]
    assert merge_overlapping_spans(spans) == [TextSpan("doc_1", 0, 50, 0.9)]


def test_negative_scores_preserve_maximum_and_avoid_zero_default() -> None:
    spans = [
        TextSpan("doc_neg", 0, 10, -0.4),
        TextSpan("doc_neg", 5, 15, -2.5),
        TextSpan("doc_neg", 30, 40, -0.2),
    ]
    assert merge_overlapping_spans(spans) == [
        TextSpan("doc_neg", 30, 40, -0.2),
        TextSpan("doc_neg", 0, 15, -0.4),
    ]


def test_consumes_one_shot_generator_without_mutating_caller_list() -> None:
    raw = [
        TextSpan("doc_x", 15, 25, 0.7),
        TextSpan("doc_x", 0, 18, 0.9),
    ]
    snapshot = list(raw)
    stream = (item for item in raw)

    result = merge_overlapping_spans(stream)
    assert result == [TextSpan("doc_x", 0, 25, 0.9)]
    assert raw == snapshot
    assert list(stream) == []


def test_output_order_uses_descending_score_and_deterministic_tie_breakers() -> None:
    spans = [
        TextSpan("doc_b", 20, 30, 0.8),
        TextSpan("doc_a", 15, 20, 0.8),
        TextSpan("doc_a", 0, 5, 0.8),
        TextSpan("doc_c", 0, 10, 0.95),
        TextSpan("doc_a", 50, 60, 0.2),
    ]
    assert merge_overlapping_spans(spans) == [
        TextSpan("doc_c", 0, 10, 0.95),
        TextSpan("doc_a", 0, 5, 0.8),
        TextSpan("doc_a", 15, 20, 0.8),
        TextSpan("doc_b", 20, 30, 0.8),
        TextSpan("doc_a", 50, 60, 0.2),
    ]


def test_large_interleaved_stream_merges_in_n_log_n() -> None:
    rng = random.Random(42)
    spans: list[Any] = []
    num_docs = 50
    chunks_per_doc = 200

    for doc_idx in range(num_docs):
        doc_id = f"doc_{doc_idx:03d}"
        for chunk_idx in range(chunks_per_doc):
            start = chunk_idx * 10
            end = start + 12
            score = 0.99 if chunk_idx == 77 else round(0.1 + (doc_idx % 7) * 0.1, 2)
            spans.append(TextSpan(doc_id=doc_id, start=start, end=end, score=score))

    rng.shuffle(spans)
    result = merge_overlapping_spans(iter(spans))

    assert len(result) == num_docs
    assert all(span.start == 0 and span.end == (chunks_per_doc - 1) * 10 + 12 for span in result)
    assert all(span.score == pytest.approx(0.99) for span in result)
    assert [span.doc_id for span in result] == [f"doc_{i:03d}" for i in range(num_docs)]
