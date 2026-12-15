"""Suite determinista pytest para #05: Build Top-K Semantic Search.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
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
SearchResult = mod.SearchResult
top_k_search = mod.top_k_search
SemanticIndex = mod.SemanticIndex


def test_top_k_search_ranks_by_cosine_and_is_scale_invariant() -> None:
    query = [1.0, 0.0]
    docs = [
        [10.0, 10.0],  # 45° -> ~0.7071
        [0.0, 5.0],    # 90° -> 0.0
        [0.2, 0.0],    # 0°  -> 1.0 (más corto pero dirección exacta)
        [-1.0, 0.0],   # 180° -> -1.0
    ]
    doc_ids = ["diag", "ortho", "exact", "opp"]

    results = top_k_search(query, docs, doc_ids, k=3)
    assert [r.doc_id for r in results] == ["exact", "diag", "ortho"]
    assert [r.rank for r in results] == [1, 2, 3]
    assert results[0].score == pytest.approx(1.0, abs=1e-12)
    assert results[1].score == pytest.approx(np.sqrt(0.5), abs=1e-12)
    assert results[2].score == pytest.approx(0.0, abs=1e-12)


def test_deterministic_tie_breaking_sorts_by_doc_id_ascending() -> None:
    query = [1.0, 0.0]
    docs = [
        [5.0, 0.0],  # score 1.0
        [0.0, 1.0],  # score 0.0
        [2.0, 0.0],  # score 1.0
        [9.0, 0.0],  # score 1.0
    ]
    doc_ids = ["doc_z", "doc_zero", "doc_a", "doc_m"]

    results = top_k_search(query, docs, doc_ids, k=3)
    assert [r.doc_id for r in results] == ["doc_a", "doc_m", "doc_z"]
    assert [r.rank for r in results] == [1, 2, 3]
    assert all(r.score == pytest.approx(1.0, abs=1e-12) for r in results)


def test_min_score_filtering_and_inclusive_boundary() -> None:
    query = [1.0, 0.0]
    docs = [
        [1.0, 0.0],   # 1.0
        [0.6, 0.8],   # 0.6
        [0.0, 1.0],   # 0.0
        [-1.0, 0.0],  # -1.0
    ]
    doc_ids = ["d1", "d2", "d3", "d4"]

    results = top_k_search(query, docs, doc_ids, k=10, min_score=0.6)
    assert [r.doc_id for r in results] == ["d1", "d2"]
    assert results[1].score == pytest.approx(0.6, abs=1e-12)


def test_k_bounds_and_empty_corpus_handling() -> None:
    docs = np.eye(3, dtype=np.float64)
    doc_ids = ["a", "b", "c"]
    query = [1.0, 0.0, 0.0]

    assert top_k_search(query, docs, doc_ids, k=0) == []
    assert top_k_search(query, docs, doc_ids, k=-5) == []

    all_res = top_k_search(query, docs, doc_ids, k=100)
    assert len(all_res) == 3
    assert [r.doc_id for r in all_res] == ["a", "b", "c"]

    assert top_k_search(query, np.empty((0, 3)), [], k=5) == []
    assert top_k_search(query, [], [], k=5) == []


def test_zero_norm_vectors_yield_zero_without_nan_or_warning() -> None:
    docs = [
        [0.0, 0.0, 0.0],
        [0.0, 2.0, 0.0],
        [1.0, 0.0, 0.0],
    ]
    doc_ids = ["null_doc", "ortho_doc", "match_doc"]

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        res = top_k_search([3.0, 0.0, 0.0], docs, doc_ids, k=3)
        zero_q_res = top_k_search([0.0, 0.0, 0.0], docs, doc_ids, k=3)

    assert not caught
    assert [r.doc_id for r in res] == ["match_doc", "null_doc", "ortho_doc"]
    assert res[1].score == 0.0 and not np.isnan(res[1].score)
    # Con query nula todos valen 0.0 -> orden lexicográfico por doc_id
    assert [r.doc_id for r in zero_q_res] == ["match_doc", "null_doc", "ortho_doc"]
    assert all(r.score == 0.0 for r in zero_q_res)


def test_semantic_index_incremental_add_and_hot_swap() -> None:
    index = SemanticIndex(dimension=2)
    assert len(index) == 0
    assert index.search([1.0, 0.0], k=3) == []

    # Escenario Paper 02 (RAG): índice 2016 vs hot-swap a índice 2018
    index.add(["leader_2016_a"], [[1.0, 0.0]])
    index.add(["leader_2016_b", "noise"], [[0.8, 0.6], [0.0, 1.0]])
    assert len(index) == 3
    assert index.search([1.0, 0.0], k=1)[0].doc_id == "leader_2016_a"

    index.clear()
    assert len(index) == 0
    index.add(["leader_2018", "other"], [[1.0, 0.0], [-1.0, 0.0]])
    res_2018 = index.search([1.0, 0.0], k=2)
    assert [r.doc_id for r in res_2018] == ["leader_2018", "other"]


def test_large_corpus_vectorized_search_accuracy() -> None:
    rng = np.random.default_rng(seed=2025)
    docs = rng.normal(size=(1000, 32))
    doc_ids = [f"doc_{i:04d}" for i in range(1000)]
    query = docs[731] * 4.2

    index = SemanticIndex()
    index.add(doc_ids, docs)
    top3 = index.search(query, k=3)

    assert len(top3) == 3
    assert top3[0].doc_id == "doc_0731"
    assert top3[0].score == pytest.approx(1.0, abs=1e-12)
    assert top3[0].score >= top3[1].score >= top3[2].score


@pytest.mark.parametrize(
    ("query", "docs", "ids"),
    [
        ([1.0, 2.0], [[1.0, 2.0]], ["d1", "d2"]),     # len(ids) != N
        ([1.0, 2.0], [[1.0, 2.0], [3.0, 4.0]], ["d1", "d1"]),  # ids duplicados
        ([1.0, 2.0], [[1.0, 2.0, 3.0]], ["d1"]),     # dim mismatch
        ([1.0, np.nan], [[1.0, 2.0]], ["d1"]),       # NaN en query
        ([1.0, 2.0], [[1.0, np.inf]], ["d1"]),       # Inf en docs
        ([], [[1.0, 2.0]], ["d1"]),                  # query vacío
    ],
)
def test_invalid_inputs_raise_value_error(query: object, docs: object, ids: list[str]) -> None:
    with pytest.raises(ValueError):
        top_k_search(query, docs, ids, k=2)  # type: ignore[arg-type]

    idx = SemanticIndex()
    with pytest.raises(ValueError):
        idx.add(["a", "a"], [[1.0, 0.0], [0.0, 1.0]])
    with pytest.raises(ValueError):
        SemanticIndex(dimension=0)
