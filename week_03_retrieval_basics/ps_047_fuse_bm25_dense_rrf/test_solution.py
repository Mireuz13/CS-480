"""Suite determinista pytest para #47: Fuse BM25 and Dense Search With RRF.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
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
FusedResult = mod.FusedResult
reciprocal_rank_fusion = mod.reciprocal_rank_fusion
fuse_bm25_and_dense = mod.fuse_bm25_and_dense
naive_raw_sum_fusion = mod.naive_raw_sum_fusion


def test_rrf_exact_math_matches_lecture_example() -> None:
    # Ejemplo exacto de Sesión 3 Slide 5 (k=60, 1-based)
    bm25 = ["doc_X", "doc_Y", "doc_Z"]
    dense = ["doc_W", "doc_X", "doc_Y"]

    fused = reciprocal_rank_fusion([bm25, dense], k=60)
    assert [r.doc_id for r in fused] == ["doc_X", "doc_Y", "doc_W", "doc_Z"]
    assert [r.rank for r in fused] == [1, 2, 3, 4]

    assert fused[0].rrf_score == pytest.approx((1 / 61) + (1 / 62), abs=1e-12)
    assert fused[0].list_ranks == (1, 2)
    assert fused[1].rrf_score == pytest.approx((1 / 62) + (1 / 63), abs=1e-12)
    assert fused[1].list_ranks == (2, 3)
    assert fused[2].rrf_score == pytest.approx(1 / 61, abs=1e-12)
    assert fused[2].list_ranks == (None, 1)
    assert fused[3].rrf_score == pytest.approx(1 / 63, abs=1e-12)
    assert fused[3].list_ranks == (3, None)


def test_rrf_retains_single_list_documents_without_dropping() -> None:
    fused = reciprocal_rank_fusion([["only_bm25"], ["only_dense"]], k=60)
    assert [r.doc_id for r in fused] == ["only_bm25", "only_dense"]
    assert fused[0].list_ranks == (1, None)
    assert fused[1].list_ranks == (None, 1)
    assert fused[0].rrf_score == pytest.approx(1 / 61, abs=1e-12)


def test_rrf_fuses_three_or_more_ranked_lists() -> None:
    r1 = ["d2", "d1", "d3"]
    r2 = ["d1", "d2", "d4"]
    r3 = ["d3", "d1", "d2"]

    fused = reciprocal_rank_fusion([r1, r2, r3], k=10)
    # d1: 1/12 + 1/11 + 1/12 ; d2: 1/11 + 1/12 + 1/13
    expected_d1 = (1 / 12) + (1 / 11) + (1 / 12)
    expected_d2 = (1 / 11) + (1 / 12) + (1 / 13)
    assert fused[0].doc_id == "d1"
    assert fused[1].doc_id == "d2"
    assert fused[0].rrf_score == pytest.approx(expected_d1, abs=1e-12)
    assert fused[1].rrf_score == pytest.approx(expected_d2, abs=1e-12)
    assert fused[0].list_ranks == (2, 1, 2)


def test_rrf_weighted_fusion_adjusts_modality_priority() -> None:
    bm25 = ["exact_sku", "semantic_match"]
    dense = ["semantic_match", "exact_sku"]

    dense_heavy = reciprocal_rank_fusion([bm25, dense], k=60, weights=[0.4, 1.6])
    assert [r.doc_id for r in dense_heavy] == ["semantic_match", "exact_sku"]
    assert dense_heavy[0].rrf_score == pytest.approx(0.4 / 62 + 1.6 / 61, abs=1e-12)


def test_rrf_deduplicates_repeated_doc_ids_within_same_list() -> None:
    # d1 aparece repetido en la lista 1 -> no debe auto-inflarse sumando 1/61 + 1/62
    bm25 = ["d1", "d1", "d2"]
    dense = ["d2", "d3"]

    fused = reciprocal_rank_fusion([bm25, dense], k=60)
    by_id = {r.doc_id: r for r in fused}
    assert by_id["d1"].list_ranks == (1, None)
    assert by_id["d1"].rrf_score == pytest.approx(1 / 61, abs=1e-12)
    assert by_id["d2"].list_ranks == (2, 1)
    assert by_id["d2"].rrf_score == pytest.approx((1 / 62) + (1 / 61), abs=1e-12)
    assert fused[0].doc_id == "d2"


def test_rrf_deterministic_tie_breaking_by_doc_id_ascending() -> None:
    list_a = ["doc_z", "other", "doc_a"]
    list_b = ["doc_a", "other", "doc_z"]

    fused = reciprocal_rank_fusion([list_a, list_b], k=60)
    # other: (2, 2) -> 2/62 = 0.032258...
    # doc_a y doc_z: (3, 1) y (1, 3) -> 1/63 + 1/61 = 0.032266... > 2/62!
    assert [r.doc_id for r in fused] == ["doc_a", "doc_z", "other"]
    assert fused[0].rrf_score == pytest.approx(fused[1].rrf_score, abs=1e-12)


def test_rrf_beats_naive_raw_sum_when_bm25_and_cosine_scales_clash() -> None:
    # Sesión 3 Slide 3: Doc B hace spam BM25 (18.5) con coseno pobre (0.20);
    # Doc A es sólido en ambos (BM25 12.0, coseno 0.88).
    bm25_scores = [("doc_A", 12.0), ("doc_B", 18.5), ("doc_C", 4.0)]
    dense_scores = [("doc_A", 0.88), ("doc_C", 0.72), ("doc_B", 0.20)]

    raw_ranked = naive_raw_sum_fusion(bm25_scores, dense_scores)
    # En suma cruda sin calibrar gana doc_B (18.70 > 12.88) porque BM25 domina la escala
    assert raw_ranked[0][0] == "doc_B"

    rrf_ranked = fuse_bm25_and_dense(bm25_scores, dense_scores, k=60)
    # En RRF gana doc_A por consenso (#2 + #1) frente a doc_B (#1 + #3)
    assert rrf_ranked[0].doc_id == "doc_A"
    assert rrf_ranked[0].list_ranks == (2, 1)


def test_empty_lists_top_k_bounds_and_invalid_args() -> None:
    assert reciprocal_rank_fusion([[], []], k=60) == []
    assert reciprocal_rank_fusion([["a", "b"], ["b"]], k=60, top_k=0) == []
    assert len(reciprocal_rank_fusion([["a", "b"], ["b"]], k=60, top_k=1)) == 1

    with pytest.raises(ValueError):
        reciprocal_rank_fusion([])
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], k=0)
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"], ["b"]], weights=[1.0])
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"], ["b"]], weights=[1.0, -0.5])
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], top_k=-1)
