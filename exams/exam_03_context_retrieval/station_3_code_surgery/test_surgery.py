"""Suite determinista pytest para Estación 3 — Cirugía de Código (exam_03_context_retrieval).

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"exam_03_station_3_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RetrievedChunk = mod.RetrievedChunk
fuse_and_pack_context = mod.fuse_and_pack_context


def _chunk(
    chunk_id: str,
    doc_id: str,
    score: float = 1.0,
    token_count: int = 100,
    text: str | None = None,
) -> Any:
    return RetrievedChunk(
        chunk_id=chunk_id,
        doc_id=doc_id,
        text=text or f"texto {chunk_id}",
        score=score,
        token_count=token_count,
    )


def test_smoke_empty_inputs_and_zero_budget() -> None:
    assert fuse_and_pack_context([], token_budget=500) == []
    assert fuse_and_pack_context([[], []], token_budget=500) == []
    assert fuse_and_pack_context([[_chunk("d1#0", "d1")]], token_budget=0) == []


def test_smoke_two_distinct_docs_with_aligned_scores() -> None:
    bm25 = [_chunk("d1#0", "d1", score=12.0, token_count=120), _chunk("d2#0", "d2", score=5.0, token_count=100)]
    dense = [_chunk("d1#0", "d1", score=0.9, token_count=120), _chunk("d2#0", "d2", score=0.4, token_count=100)]
    result = fuse_and_pack_context([bm25, dense], token_budget=300)
    assert [c.chunk_id for c in result] == ["d1#0", "d2#0"]


def test_smoke_retrieved_chunk_validation() -> None:
    with pytest.raises(ValueError):
        RetrievedChunk("", "d1", "txt", 1.0, 10)
    with pytest.raises(ValueError):
        RetrievedChunk("d1#0", "", "txt", 1.0, 10)
    with pytest.raises(ValueError):
        RetrievedChunk("d1#0", "d1", "txt", float("nan"), 10)
    with pytest.raises(ValueError):
        RetrievedChunk("d1#0", "d1", "txt", 1.0, 0)


def test_rejects_invalid_budget_and_rrf_parameters() -> None:
    with pytest.raises(ValueError):
        fuse_and_pack_context([], token_budget=-1)
    with pytest.raises(ValueError):
        fuse_and_pack_context([], token_budget=100, rrf_k=0)
    with pytest.raises(ValueError):
        fuse_and_pack_context([], token_budget=100, max_chunks_per_doc=0)


def test_rrf_ignores_incompatible_raw_bm25_vs_cosine_scales() -> None:
    # BM25 tiene escala [0..30] donde d_spam domina en score crudo,
    # pero d_consensus es #2 en BM25 y #1 en Denso -> debe ganar RRF.
    bm25 = [
        _chunk("d_spam#0", "d_spam", score=25.0, token_count=100),
        _chunk("d_consensus#0", "d_consensus", score=14.0, token_count=100),
        _chunk("d_tail#0", "d_tail", score=1.0, token_count=100),
    ]
    dense = [
        _chunk("d_consensus#0", "d_consensus", score=0.92, token_count=100),
        _chunk("d_tail#0", "d_tail", score=0.85, token_count=100),
        _chunk("d_spam#0", "d_spam", score=0.10, token_count=100),
    ]
    # Presupuesto para 2 chunks: evita efectos de ordenamiento >2 y aísla RRF puro.
    result = fuse_and_pack_context([bm25, dense], token_budget=200, rrf_k=60)
    assert [c.chunk_id for c in result] == ["d_consensus#0", "d_spam#0"]


def test_intra_list_duplicate_chunk_id_does_not_inflate_rrf() -> None:
    # d_dup aparece 2 veces en bm25 (rango 1 y 2) y último en dense (rango 5).
    # Sin deduplicar intra-lista sumaría 1/61 + 1/62 + 1/65; deduplicado suma 1/61 + 1/65 < d_clean (1/63 + 1/61).
    bm25 = [
        _chunk("d_dup#0", "d_dup", score=10.0, token_count=100),
        _chunk("d_dup#0", "d_dup", score=9.0, token_count=100),
        _chunk("d_clean#0", "d_clean", score=8.0, token_count=100),
    ]
    dense = [
        _chunk("d_clean#0", "d_clean", score=0.95, token_count=100),
        _chunk("d_x1#0", "d_x1", score=0.80, token_count=100),
        _chunk("d_x2#0", "d_x2", score=0.70, token_count=100),
        _chunk("d_x3#0", "d_x3", score=0.60, token_count=100),
        _chunk("d_dup#0", "d_dup", score=0.20, token_count=100),
    ]
    result = fuse_and_pack_context([bm25, dense], token_budget=100, rrf_k=60)
    assert [c.chunk_id for c in result] == ["d_clean#0"]


def test_deduplicates_by_doc_id_respecting_max_chunks_per_doc() -> None:
    bm25 = [
        _chunk("d1#0", "d1", score=10.0, token_count=100),
        _chunk("d1#1", "d1", score=9.5, token_count=100),
        _chunk("d1#2", "d1", score=9.0, token_count=100),
        _chunk("d2#0", "d2", score=8.0, token_count=100),
        _chunk("d3#0", "d3", score=7.0, token_count=100),
    ]
    dense = list(bm25)

    unique_docs = fuse_and_pack_context([bm25, dense], token_budget=300, max_chunks_per_doc=1)
    assert [c.chunk_id for c in unique_docs] == ["d1#0", "d3#0", "d2#0"]

    two_per_doc = fuse_and_pack_context([bm25, dense], token_budget=300, max_chunks_per_doc=2)
    assert [c.chunk_id for c in two_per_doc] == ["d1#0", "d2#0", "d1#1"]


def test_budget_skips_oversized_chunk_and_keeps_doc_slot_when_rejected() -> None:
    # d1#huge (250t) excede token_budget=200; no debe marcar d1 como usado ni hacer break,
    # permitiendo empaquetar d2#0 (120t) y d1#short (80t) -> [d2#0, d1#short] = 200t exactos.
    bm25 = [
        _chunk("d1#huge", "d1", score=15.0, token_count=250),
        _chunk("d2#0", "d2", score=12.0, token_count=120),
        _chunk("d1#short", "d1", score=8.0, token_count=80),
        _chunk("d3#0", "d3", score=5.0, token_count=90),
    ]
    dense = list(bm25)

    result = fuse_and_pack_context([bm25, dense], token_budget=200, max_chunks_per_doc=1)
    assert [c.chunk_id for c in result] == ["d2#0", "d1#short"]
    assert sum(c.token_count for c in result) == 200


def test_edge_ordering_mitigates_lost_in_the_middle_for_odd_and_even_counts() -> None:
    # Paper 01: de [c1, c2, c3, c4, c5, c6] -> [c1, c3, c5, c6, c4, c2]
    chunks_6 = [_chunk(f"d{i}#0", f"d{i}", score=10.0 - i, token_count=50) for i in range(1, 7)]
    out_6 = fuse_and_pack_context([chunks_6, chunks_6], token_budget=300)
    assert [c.chunk_id for c in out_6] == ["d1#0", "d3#0", "d5#0", "d6#0", "d4#0", "d2#0"]

    chunks_5 = chunks_6[:5]
    out_5 = fuse_and_pack_context([chunks_5, chunks_5], token_budget=250)
    assert [c.chunk_id for c in out_5] == ["d1#0", "d3#0", "d5#0", "d4#0", "d2#0"]


def test_deterministic_tie_breaking_and_one_shot_generators() -> None:
    # d_b y d_a empatan en RRF (1/61 + 1/62); d_b aparece antes en orden de inserción,
    # pero el desempate determinista por (doc_id, chunk_id) debe poner d_a primero.
    bm25_src = [_chunk("d_b#0", "d_b", score=5.0), _chunk("d_a#0", "d_a", score=4.0)]
    dense_src = [_chunk("d_a#0", "d_a", score=0.9), _chunk("d_b#0", "d_b", score=0.8)]

    def gen_lists() -> Iterator[Iterator[Any]]:
        yield (item for item in bm25_src)
        yield (item for item in dense_src)

    result = fuse_and_pack_context(gen_lists(), token_budget=200)
    assert [c.chunk_id for c in result] == ["d_a#0", "d_b#0"]
