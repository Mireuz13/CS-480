"""Suite determinista pytest para w00_10: Similitud Coseno Vectorizada con NumPy.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import ast
import importlib.util
import inspect
import os
import sys
import warnings
from pathlib import Path
from types import ModuleType

import numpy as np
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
SearchMatch = mod.SearchMatch
cosine_similarities = mod.cosine_similarities
top_k_cosine = mod.top_k_cosine


def test_exact_cosine_values_and_scale_invariance() -> None:
    query = [3.0, 4.0]
    docs = [
        [300.0, 400.0],  # misma dirección (1.0)
        [-4.0, 3.0],     # ortogonal (0.0)
        [-6.0, -8.0],    # opuesto (-1.0)
    ]
    scores = cosine_similarities(query, docs)
    assert scores.dtype == np.float64
    assert scores.shape == (3,)
    np.testing.assert_allclose(scores, np.array([1.0, 0.0, -1.0]), atol=1e-12)


def test_vectorized_100_documents_and_top_k_ranking() -> None:
    rng = np.random.default_rng(seed=42)
    docs = rng.normal(size=(100, 64))
    query = docs[37] * 2.5  # el documento 37 debe ser el match #1 con score ~1.0

    scores = cosine_similarities(query, docs)
    assert scores.shape == (100,)
    assert scores[37] == pytest.approx(1.0, abs=1e-12)

    top3 = top_k_cosine(query, docs, k=3)
    assert len(top3) == 3
    assert top3[0].index == 37
    assert top3[0].score == pytest.approx(1.0, abs=1e-12)
    assert top3[0].score >= top3[1].score >= top3[2].score


def test_zero_norm_document_vectors_produce_zero_without_nan_or_warning() -> None:
    query = np.array([1.0, 2.0, 2.0])
    docs = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 2.0, 2.0],
            [0.0, 0.0, 0.0],
        ]
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        scores = cosine_similarities(query, docs)

    assert not caught
    assert not np.any(np.isnan(scores))
    np.testing.assert_allclose(scores, np.array([0.0, 1.0, 0.0]), atol=1e-12)


def test_zero_norm_query_returns_all_zeros_without_nan_or_warning() -> None:
    query = np.zeros(4)
    docs = np.eye(4)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        scores = cosine_similarities(query, docs)

    assert not caught
    assert not np.any(np.isnan(scores))
    np.testing.assert_allclose(scores, np.zeros(4))


def test_top_k_tie_breaking_is_deterministic_by_lowest_index() -> None:
    query = [1.0, 0.0]
    docs = [
        [0.0, 1.0],  # 0.0
        [2.0, 0.0],  # 1.0 (empate #1)
        [0.5, 0.5],  # ~0.707
        [5.0, 0.0],  # 1.0 (empate #2)
    ]
    matches = top_k_cosine(query, docs, k=2)
    assert [m.index for m in matches] == [1, 3]
    assert matches[0].score == pytest.approx(1.0)
    assert matches[1].score == pytest.approx(1.0)


def test_empty_documents_and_k_bounds() -> None:
    empty_docs = np.empty((0, 8), dtype=np.float64)
    query = np.ones(8, dtype=np.float64)

    scores = cosine_similarities(query, empty_docs)
    assert scores.shape == (0,)
    assert top_k_cosine(query, empty_docs, k=5) == []

    docs = np.eye(3)
    assert top_k_cosine([1.0, 0.0, 0.0], docs, k=0) == []
    assert len(top_k_cosine([1.0, 0.0, 0.0], docs, k=10)) == 3


@pytest.mark.parametrize(
    ("query", "docs"),
    [
        ([[1.0, 2.0]], [[1.0, 2.0]]),       # query 2D
        ([], np.empty((1, 0))),             # query vacío
        ([1.0, 2.0], [1.0, 2.0]),           # docs 1D
        ([1.0, 2.0], [[1.0, 2.0, 3.0]]),    # dimensión incompatible
        ([1.0, np.nan], [[1.0, 2.0]]),      # NaN en query
        ([1.0, 2.0], [[1.0, np.inf]]),      # Inf en docs
    ],
)
def test_invalid_shapes_or_non_finite_values_raise_value_error(
    query: object, docs: object
) -> None:
    with pytest.raises(ValueError):
        cosine_similarities(query, docs)  # type: ignore[arg-type]


def test_top_k_negative_k_raises_value_error() -> None:
    with pytest.raises(ValueError):
        top_k_cosine([1.0, 0.0], [[1.0, 0.0]], k=-1)


def test_cosine_similarities_contains_no_python_loops() -> None:
    np.testing.assert_allclose(cosine_similarities([1.0, 0.0], [[1.0, 0.0]]), [1.0])
    source = inspect.getsource(cosine_similarities)
    tree = ast.parse(source)
    loop_nodes = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.ListComp, ast.GeneratorExp))
    ]
    assert loop_nodes == [], "cosine_similarities debe ser 100% vectorizada en NumPy sin bucles."
