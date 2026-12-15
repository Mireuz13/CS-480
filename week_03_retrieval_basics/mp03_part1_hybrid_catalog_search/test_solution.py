"""Suite determinista pytest para MP3 Parte 1 (Proyecto 03): Search the Problem Catalog.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import dataclasses
import importlib.util
import math
import os
import sys
import warnings
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray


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
CatalogEntry = mod.CatalogEntry
IndexedChunk = mod.IndexedChunk
SearchHit = mod.SearchHit
EvalMetrics = mod.EvalMetrics
chunk_entry = mod.chunk_entry
chunk_catalog = mod.chunk_catalog
tokenize = mod.tokenize
BM25Index = mod.BM25Index
l2_normalize = mod.l2_normalize
DenseVectorIndex = mod.DenseVectorIndex
reciprocal_rank_fusion = mod.reciprocal_rank_fusion
HybridCatalogSearch = mod.HybridCatalogSearch
deduplicate_doc_ids = mod.deduplicate_doc_ids
compute_recall_at_k = mod.compute_recall_at_k
compute_reciprocal_rank = mod.compute_reciprocal_rank
evaluate_retrieval = mod.evaluate_retrieval


class ScriptedConceptEmbedder:
    """Embedder determinista offline para simular un bi-encoder semántico tipo DPR."""

    def __init__(
        self,
        phrase_vectors: dict[str, Sequence[float]] | None = None,
        *,
        query_vectors: dict[str, Sequence[float]] | None = None,
        dim: int = 8,
        fail_on_embed_texts: Exception | None = None,
        return_wrong_rows: bool = False,
        return_nan_rows: bool = False,
    ) -> None:
        self._dim = dim
        self._phrase_vectors: dict[str, NDArray[np.float64]] = {}
        if phrase_vectors:
            for key, vec in phrase_vectors.items():
                arr = np.asarray(vec, dtype=np.float64)
                assert arr.shape == (dim,)
                self._phrase_vectors[key.lower()] = arr
        self._query_vectors: dict[str, NDArray[np.float64]] = {}
        if query_vectors:
            for key, vec in query_vectors.items():
                arr = np.asarray(vec, dtype=np.float64)
                assert arr.shape == (dim,)
                self._query_vectors[key.lower()] = arr
        self._fail_on_embed_texts = fail_on_embed_texts
        self._return_wrong_rows = return_wrong_rows
        self._return_nan_rows = return_nan_rows
        self.embed_texts_calls = 0
        self.embed_query_calls = 0

    def _encode_one(self, text: str, rules: dict[str, NDArray[np.float64]]) -> NDArray[np.float64]:
        lowered = text.lower()
        acc = np.zeros(self._dim, dtype=np.float64)
        matched = False
        for phrase, vec in rules.items():
            if phrase in lowered:
                acc = acc + vec
                matched = True
        if not matched:
            # Stable orthogonal fallback when no concept rule matches
            acc[-1] = 1.0
        return acc

    def embed_texts(self, texts: Sequence[str]) -> NDArray[np.float64]:
        self.embed_texts_calls += 1
        if self._fail_on_embed_texts is not None:
            raise self._fail_on_embed_texts
        if self._return_wrong_rows:
            return np.ones((len(texts) + 1, self._dim), dtype=np.float64)
        rows = [self._encode_one(t, self._phrase_vectors) for t in texts]
        mat = np.vstack(rows) if rows else np.zeros((0, self._dim), dtype=np.float64)
        if self._return_nan_rows and mat.shape[0] > 0:
            mat[0, 0] = float("nan")
        return mat

    def embed_query(self, query: str) -> NDArray[np.float64]:
        self.embed_query_calls += 1
        rules = self._query_vectors if self._query_vectors else self._phrase_vectors
        return self._encode_one(query, rules)


def _make_sample_chunks(texts: Sequence[tuple[str, str]]) -> list[Any]:
    return [
        IndexedChunk(
            chunk_id=f"{doc_id}#c0",
            doc_id=doc_id,
            chunk_index=0,
            text=text,
            char_start=0,
            char_end=len(text),
            section="Main",
            title=doc_id,
        )
        for doc_id, text in texts
    ]


# ---------------------------------------------------------------------------
# Etapa 1: Modelos, Chunker con Provenance & Invariante raw[start:end]
# ---------------------------------------------------------------------------


def test_stage1_models_immutable_and_validated() -> None:
    entry = CatalogEntry(
        doc_id="ps_040",
        title="BM25 From Scratch",
        content="# Intro\nContenido técnico",
        tags=("bm25", "retrieval"),
        source="week_03",
    )
    assert dataclasses.is_dataclass(entry)
    with pytest.raises(dataclasses.FrozenInstanceError):
        entry.title = "Mutated"

    with pytest.raises(ValueError):
        CatalogEntry(doc_id="   ", title="Empty", content="ok")

    chunk = IndexedChunk(
        chunk_id="ps_040#c0",
        doc_id="ps_040",
        chunk_index=0,
        text="Contenido técnico",
        char_start=8,
        char_end=25,
        section="Intro",
        title="BM25 From Scratch",
    )
    assert entry.content[chunk.char_start : chunk.char_end] == chunk.text
    with pytest.raises(ValueError):
        IndexedChunk(
            chunk_id="ps_040#c0",
            doc_id="ps_040",
            chunk_index=0,
            text="Mismatch",
            char_start=0,
            char_end=3,
        )

    hit = SearchHit(
        doc_id="ps_040",
        chunk_id="ps_040#c0",
        score=0.0325,
        rank=1,
        text="Contenido técnico",
        retriever="hybrid",
        bm25_rank=1,
        dense_rank=2,
    )
    assert hit.rank == 1
    with pytest.raises(ValueError):
        SearchHit(doc_id="ps_040", chunk_id="ps_040#c0", score=1.0, rank=0, text="x")
    with pytest.raises(ValueError):
        SearchHit(
            doc_id="ps_040",
            chunk_id="ps_040#c0",
            score=float("nan"),
            rank=1,
            text="x",
        )

    metrics = EvalMetrics(recall_at_k=0.75, mrr=0.8333, k=5, num_queries=4, skipped_queries=1)
    assert metrics.k == 5
    with pytest.raises(ValueError):
        EvalMetrics(recall_at_k=1.2, mrr=0.5, k=5, num_queries=1)


def test_stage1_chunk_entry_provenance_and_slice_invariant() -> None:
    raw_content = (
        "  # Políticas de Reembolso\n"
        "El reembolso aplica tras 48 horas hábiles. Sujeto a términos vigentes.\n\n"
        "```python\n"
        "# Este comentario NO es un encabezado Markdown\n"
        "def approve_refund(hours: int) -> bool:\n"
        "    return hours >= 48\n"
        "```\n\n"
        "## Excepciones\n"
        "Los pedidos digitales descargados no admiten devolución. Sujeto a términos vigentes.\n"
    )
    entry = CatalogEntry(doc_id="faq_refunds", title="Reembolsos", content=raw_content)

    chunks = chunk_entry(entry, chunk_size=110, overlap=24)
    assert len(chunks) >= 3

    for expected_idx, chunk in enumerate(chunks):
        assert chunk.doc_id == "faq_refunds"
        assert chunk.chunk_index == expected_idx
        assert chunk.chunk_id == f"faq_refunds#c{expected_idx}"
        assert chunk.title == "Reembolsos"
        # Core provenance invariant: exact slice on original content
        assert entry.content[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.text == chunk.text.strip()
        assert len(chunk.text) <= 110

    # First chunk must carry section "Políticas de Reembolso"
    assert chunks[0].section == "Políticas de Reembolso"
    # None of the chunks may treat the Python comment as a Markdown section
    assert all("comentario" not in c.section.lower() for c in chunks)
    # Chunk starting in the second section must carry "Excepciones"
    exc_chunks = [c for c in chunks if "devolución" in c.text]
    assert exc_chunks
    assert any(c.section == "Excepciones" for c in exc_chunks)
    # No mid-word slicing at chunk boundaries in prose
    assert all(not c.text.startswith("embolso") for c in chunks)


def test_stage1_chunker_edge_cases_long_unbroken_token_and_empty_doc() -> None:
    empty_entry = CatalogEntry(doc_id="empty", title="Vacío", content="   \n\t  ")
    assert chunk_entry(empty_entry, chunk_size=50, overlap=10) == []

    with pytest.raises(ValueError):
        chunk_entry(empty_entry, chunk_size=0, overlap=0)
    with pytest.raises(ValueError):
        chunk_entry(empty_entry, chunk_size=50, overlap=-1)
    with pytest.raises(ValueError):
        chunk_entry(empty_entry, chunk_size=50, overlap=50)

    long_url = "https://api.cs480.edu/v2/" + ("x" * 220)
    url_entry = CatalogEntry(doc_id="url_doc", title="URL", content=long_url)
    url_chunks = chunk_entry(url_entry, chunk_size=80, overlap=20)
    assert len(url_chunks) >= 4
    for chunk in url_chunks:
        assert url_entry.content[chunk.char_start : chunk.char_end] == chunk.text
    assert url_chunks[0].char_start == 0
    assert url_chunks[-1].char_end == len(long_url)
    # Strict monotonic forward progress
    starts = [c.char_start for c in url_chunks]
    assert starts == sorted(set(starts))


def test_stage1_chunk_catalog_rejects_duplicate_doc_ids() -> None:
    entries = [
        CatalogEntry(doc_id="doc_a", title="A", content="Alpha text."),
        CatalogEntry(doc_id="doc_a", title="A dup", content="Duplicate doc_id."),
    ]
    with pytest.raises(ValueError, match="Duplicate"):
        chunk_catalog(entries, chunk_size=100, overlap=10)


# ---------------------------------------------------------------------------
# Etapa 2: Índice BM25 Desde Cero
# ---------------------------------------------------------------------------


def test_stage2_bm25_tf_saturation_length_norm_and_smoothed_idf() -> None:
    assert tokenize("Error ERR_AUTH_409 en RAG-Sequence v2!") == [
        "error",
        "err_auth_409",
        "en",
        "rag",
        "sequence",
        "v2",
    ]

    # Same document length (20 tokens each) for TF saturation check on "kubernetes"
    concise_once = "kubernetes " + " ".join(f"u{i}" for i in range(19))
    spam_twenty = ("kubernetes " * 20).strip()
    # Verbose document with same tf=1 as concise_once, padded to 40 tokens
    verbose_once = "kubernetes " + " ".join(f"w{i}" for i in range(39))
    common_tail = " ".join(["api"] + [f"z{i}" for i in range(19)])

    chunks = _make_sample_chunks(
        [
            ("d_once", f"{concise_once} api"),
            ("d_spam", f"{spam_twenty} api"),
            ("d_verbose", f"{verbose_once} api"),
            ("d_other", common_tail),
        ]
    )
    bm25 = BM25Index(chunks, k1=1.5, b=0.75)

    # Smoothed IDF stays strictly positive even when "api" appears in 4/4 (100%) of chunks
    assert bm25.idf("api") > 0.0

    scores = bm25.score_all("kubernetes")
    s_once, s_spam, s_verbose, s_other = scores
    assert s_other == 0.0
    # TF saturation: 20x repetitions cannot yield 20x score (bounded below k1 + 1 = 2.5x)
    assert s_spam > s_once > 0.0
    assert s_spam < 2.6 * s_once
    # Length normalization: concise doc outperforms verbose doc for the same tf=1
    assert s_once > s_verbose


def test_stage2_bm25_exact_identifiers_and_empty_edges() -> None:
    chunks = _make_sample_chunks(
        [
            ("d_401", "Auth middleware raised ERR_AUTH_401 unauthorized token expired."),
            ("d_409", "Concurrency guard raised ERR_AUTH_409 version conflict on pod v2."),
            ("d_500", "Upstream HTTP 500 internal error without error code."),
        ]
    )
    bm25 = BM25Index(chunks)

    hits = bm25.search("ERR_AUTH_409", top_k=5)
    assert len(hits) == 1
    assert hits[0].doc_id == "d_409"
    assert hits[0].rank == 1
    assert hits[0].retriever == "bm25"

    # Zero-overlap lexical query returns [] (never pollutes with 0.0-score docs)
    assert bm25.search("nonexistent_identifier_xyz", top_k=5) == []
    assert bm25.search("   ", top_k=5) == []
    assert bm25.search("ERR_AUTH_409", top_k=0) == []

    # Empty corpus is handled safely without ZeroDivisionError
    empty_bm25 = BM25Index([])
    assert empty_bm25.score_all("anything") == []
    assert empty_bm25.search("anything") == []


# ---------------------------------------------------------------------------
# Etapa 3: Índice Denso Vectorizado en NumPy
# ---------------------------------------------------------------------------


def test_stage3_l2_normalize_and_dense_zero_vector_safety() -> None:
    # Unnormalized long vector [10, 10] (45 deg) vs short aligned [2, 0] (0 deg) vs zero [0, 0]
    raw = np.array([[10.0, 10.0], [2.0, 0.0], [0.0, 0.0]], dtype=np.float64)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        normed = l2_normalize(raw)
    assert not caught
    assert np.allclose(normed[0], [math.sqrt(0.5), math.sqrt(0.5)])
    assert np.allclose(normed[1], [1.0, 0.0])
    assert np.allclose(normed[2], [0.0, 0.0])
    assert not np.any(np.isnan(normed))

    chunks = _make_sample_chunks(
        [
            ("d_long_45deg", "long vector"),
            ("d_short_0deg", "aligned vector"),
            ("d_zero_vec", "null vector"),
        ]
    )
    embedder = ScriptedConceptEmbedder(
        {
            "long vector": [10.0, 10.0, 0.0],
            "aligned vector": [2.0, 0.0, 0.0],
            "null vector": [0.0, 0.0, 0.0],
            "find aligned": [1.0, 0.0, 0.0],
            "null query": [0.0, 0.0, 0.0],
        },
        dim=3,
    )
    dense = DenseVectorIndex(chunks, embedder)
    hits = dense.search("find aligned", top_k=3)
    # Cosine similarity after L2 norm crowns aligned [2,0] over [10,10], and zero vector gets 0.0 (not NaN!)
    assert [h.doc_id for h in hits] == ["d_short_0deg", "d_long_45deg", "d_zero_vec"]
    assert hits[0].score == pytest.approx(1.0)
    assert hits[1].score == pytest.approx(math.sqrt(0.5))
    assert hits[2].score == pytest.approx(0.0)

    # Zero-norm query vector returns finite 0.0 scores without NaN
    zero_scores = dense.score_all("null query")
    assert np.allclose(zero_scores, [0.0, 0.0, 0.0])
    assert not np.any(np.isnan(zero_scores))


def test_stage3_dense_semantic_paraphrase_retrieval() -> None:
    chunks = _make_sample_chunks(
        [
            ("d_battery", "Thermal management for lithium cells inside portable workstations."),
            ("d_sql", "Transactional isolation levels and B-tree index scans in Postgres."),
            ("d_cache", "Static prompt prefix layout improves key-value cache reuse."),
        ]
    )
    embedder = ScriptedConceptEmbedder(
        {
            "lithium cells": [1.0, 0.0, 0.0, 0.0],
            "energy autonomy": [0.98, 0.05, 0.0, 0.0],
            "postgres": [0.0, 1.0, 0.0, 0.0],
            "prefix layout": [0.0, 0.0, 1.0, 0.0],
        },
        dim=4,
    )
    bm25 = BM25Index(chunks)
    dense = DenseVectorIndex(chunks, embedder)

    semantic_query = "energy autonomy"
    # Zero lexical overlap: BM25 finds nothing
    assert bm25.search(semantic_query, top_k=3) == []
    # Dense captures the semantic paraphrase at rank #1
    dense_hits = dense.search(semantic_query, top_k=3)
    assert dense_hits[0].doc_id == "d_battery"
    assert dense_hits[0].retriever == "dense"


def test_stage2_and_stage3_validation_errors() -> None:
    chunks = _make_sample_chunks([("d1", "hello world")])
    with pytest.raises(ValueError):
        BM25Index(chunks, k1=-0.1)
    with pytest.raises(ValueError):
        BM25Index(chunks, b=1.2)

    bad_rows = ScriptedConceptEmbedder(dim=3, return_wrong_rows=True)
    with pytest.raises(ValueError, match="shape"):
        DenseVectorIndex(chunks, bad_rows)

    nan_emb = ScriptedConceptEmbedder(dim=3, return_nan_rows=True)
    with pytest.raises(ValueError, match="finite"):
        DenseVectorIndex(chunks, nan_emb)

    class BadQueryDimEmbedder(ScriptedConceptEmbedder):
        def embed_query(self, query: str) -> NDArray[np.float64]:
            return np.ones((self._dim + 2,), dtype=np.float64)

    valid_emb = BadQueryDimEmbedder({"hello": [1.0, 0.0, 0.0]}, dim=3)
    dense = DenseVectorIndex(chunks, valid_emb)
    with pytest.raises(ValueError, match="shape"):
        dense.score_all("hello")


# ---------------------------------------------------------------------------
# Etapa 4: Fusión Híbrida RRF, Deduplicación por doc_id & Hot-Swapping
# ---------------------------------------------------------------------------


def test_stage4_reciprocal_rank_fusion_math_and_partial_lists() -> None:
    # Session 3 Slide 5 numeric check (k=60, 1-based):
    # BM25:  [doc_X, doc_Y, doc_Z]
    # Dense: [doc_W, doc_X, doc_Y]
    bm25_hits = [
        SearchHit(doc_id="doc_X", chunk_id="doc_X#c0", score=5.0, rank=1, text="x", retriever="bm25"),
        SearchHit(doc_id="doc_Y", chunk_id="doc_Y#c0", score=4.0, rank=2, text="y", retriever="bm25"),
        SearchHit(doc_id="doc_Z", chunk_id="doc_Z#c0", score=3.0, rank=3, text="z", retriever="bm25"),
    ]
    dense_hits = [
        SearchHit(doc_id="doc_W", chunk_id="doc_W#c0", score=0.95, rank=1, text="w", retriever="dense"),
        SearchHit(doc_id="doc_X", chunk_id="doc_X#c0", score=0.88, rank=2, text="x", retriever="dense"),
        SearchHit(doc_id="doc_Y", chunk_id="doc_Y#c0", score=0.80, rank=3, text="y", retriever="dense"),
    ]

    fused = reciprocal_rank_fusion([bm25_hits, dense_hits], k=60, top_k=4)
    assert [h.doc_id for h in fused] == ["doc_X", "doc_Y", "doc_W", "doc_Z"]
    assert fused[0].score == pytest.approx(1.0 / 61.0 + 1.0 / 62.0)
    assert fused[1].score == pytest.approx(1.0 / 62.0 + 1.0 / 63.0)
    # Single-list items are preserved, not discarded; doc_W is rank 1 (1/61), doc_Z is rank 3 (1/63)
    assert fused[2].score == pytest.approx(1.0 / 61.0)
    assert fused[3].score == pytest.approx(1.0 / 63.0)
    assert fused[0].bm25_rank == 1
    assert fused[0].dense_rank == 2
    assert fused[2].bm25_rank is None
    assert fused[2].dense_rank == 1
    assert all(h.retriever == "hybrid" for h in fused)

    with pytest.raises(ValueError):
        reciprocal_rank_fusion([bm25_hits], k=0)
    assert reciprocal_rank_fusion([bm25_hits], k=60, top_k=0) == []


def test_stage4_rrf_and_search_deduplicate_by_doc_id() -> None:
    # A long document split into 4 chunks all matching "retry" must NOT crowd out doc_other
    long_content = " ".join(f"retry policy step {i} backoff window." for i in range(12))
    other_content = "retry queue dead-letter handling."
    entries = [
        CatalogEntry(doc_id="doc_long", title="Long Retry Guide", content=long_content),
        CatalogEntry(doc_id="doc_other", title="Other Retry Doc", content=other_content),
    ]
    embedder = ScriptedConceptEmbedder(
        {
            "retry policy": [1.0, 0.2, 0.0],
            "retry queue": [0.9, 0.4, 0.0],
            "retry": [1.0, 0.2, 0.0],
        },
        dim=3,
    )
    searcher = HybridCatalogSearch(embedder, entries=entries, chunk_size=80, overlap=10)

    # Chunk-level view shows multiple chunks of doc_long
    raw_bm25_chunks = searcher.search_bm25("retry", top_k=6, deduplicate=False)
    assert sum(1 for h in raw_bm25_chunks if h.doc_id == "doc_long") >= 3

    # Deduplicated hybrid search returns each doc_id at most once, letting doc_other into top_k=2
    hybrid_hits = searcher.search("retry", top_k=2)
    assert len(hybrid_hits) == 2
    assert len({h.doc_id for h in hybrid_hits}) == 2
    assert {h.doc_id for h in hybrid_hits} == {"doc_long", "doc_other"}

    # Direct reciprocal_rank_fusion also prevents multi-chunk self-inflation inside one list
    multi_chunk_list = [
        SearchHit(doc_id="doc_long", chunk_id="doc_long#c0", score=5.0, rank=1, text="a", retriever="bm25"),
        SearchHit(doc_id="doc_long", chunk_id="doc_long#c1", score=4.9, rank=2, text="b", retriever="bm25"),
        SearchHit(doc_id="doc_long", chunk_id="doc_long#c2", score=4.8, rank=3, text="c", retriever="bm25"),
        SearchHit(doc_id="doc_other", chunk_id="doc_other#c0", score=4.0, rank=4, text="d", retriever="bm25"),
    ]
    dense_list = [
        SearchHit(doc_id="doc_other", chunk_id="doc_other#c0", score=0.95, rank=1, text="d", retriever="dense"),
        SearchHit(doc_id="doc_long", chunk_id="doc_long#c0", score=0.70, rank=2, text="a", retriever="dense"),
    ]
    fused = reciprocal_rank_fusion([multi_chunk_list, dense_list], k=60, top_k=2, deduplicate=True)
    # In collapsed BM25: doc_long=rank 1, doc_other=rank 2 -> both tie at 1/61 + 1/62, tie-break doc_id
    assert fused[0].score == pytest.approx(1.0 / 61.0 + 1.0 / 62.0)
    assert fused[1].score == pytest.approx(1.0 / 61.0 + 1.0 / 62.0)
    assert [h.doc_id for h in fused] == ["doc_long", "doc_other"]


def test_stage4_hybrid_search_end_to_end_provenance_and_ranks() -> None:
    entries = [
        CatalogEntry(
            doc_id="ps_001",
            title="Parse Model JSON",
            content="# Extraction\nStrip think blocks before raw_decode parsing.",
        ),
        CatalogEntry(
            doc_id="ps_040",
            title="BM25 From Scratch",
            content="# Scoring\nUse TF saturation and smoothed IDF > 0.",
        ),
    ]
    embedder = ScriptedConceptEmbedder(
        {
            "raw_decode": [1.0, 0.0, 0.0],
            "smoothed idf": [0.0, 1.0, 0.0],
            "parse json": [0.95, 0.05, 0.0],
        },
        dim=3,
    )
    searcher = HybridCatalogSearch(embedder, entries=entries, chunk_size=200, overlap=20)
    hits = searcher.search("raw_decode parse json", top_k=2)

    assert len(hits) == 2
    assert hits[0].doc_id == "ps_001"
    assert hits[0].section == "Extraction"
    assert hits[0].title == "Parse Model JSON"
    assert entries[0].content[hits[0].char_start : hits[0].char_end] == hits[0].text
    assert hits[0].bm25_rank == 1
    assert hits[0].dense_rank == 1
    assert searcher.search("raw_decode", top_k=0) == []


def test_stage4_hot_swapping_updates_world_knowledge_without_reinit() -> None:
    # Paper 02 (RAG, Lewis et al. 2020) §4.5: Index Hot-Swapping (2016 vs 2018 world leaders)
    entries_2016 = [
        CatalogEntry(
            doc_id="peru_leader",
            title="Head of State: Peru (2016)",
            content="In December 2016, the President of Peru is Pedro Pablo Kuczynski.",
        ),
        CatalogEntry(
            doc_id="uk_leader",
            title="Prime Minister: UK (2016)",
            content="In December 2016, the Prime Minister of the United Kingdom is Theresa May.",
        ),
    ]
    entries_2018 = [
        CatalogEntry(
            doc_id="peru_leader_2018",
            title="Head of State: Peru (2018)",
            content="In December 2018, the President of Peru is Martin Vizcarra.",
        ),
        CatalogEntry(
            doc_id="uk_leader_2018",
            title="Prime Minister: UK (2018)",
            content="In December 2018, the Prime Minister of the United Kingdom is Theresa May.",
        ),
    ]
    embedder = ScriptedConceptEmbedder(
        {
            "president of peru": [1.0, 0.0, 0.0],
            "prime minister": [0.0, 1.0, 0.0],
        },
        dim=3,
    )

    searcher = HybridCatalogSearch(
        embedder,
        entries=entries_2016,
        index_version="2016-12",
    )
    assert searcher.index_version == "2016-12"
    assert searcher.swap_count == 0
    assert searcher.num_docs == 2

    hits_2016 = searcher.search("Who is the President of Peru?", top_k=2)
    assert hits_2016[0].doc_id == "peru_leader"
    assert "Kuczynski" in hits_2016[0].text

    # Hot-swap non-parametric index on the exact same client instance
    new_ver = searcher.swap_index(entries_2018, version="2018-12")
    assert new_ver == "2018-12"
    assert searcher.index_version == "2018-12"
    assert searcher.swap_count == 1
    assert searcher.num_docs == 2

    hits_2018 = searcher.search("Who is the President of Peru?", top_k=2)
    assert hits_2018[0].doc_id == "peru_leader_2018"
    assert "Vizcarra" in hits_2018[0].text
    assert all("Kuczynski" not in c.text for c in searcher.chunks)


def test_stage4_hot_swap_atomic_rollback_on_failure() -> None:
    v1_entries = [
        CatalogEntry(doc_id="stable_v1", title="Stable", content="Stable v1 index entry.")
    ]

    class FlakyEmbedder(ScriptedConceptEmbedder):
        def __init__(self) -> None:
            super().__init__({"stable": [1.0, 0.0]}, dim=2)
            self.should_fail = False

        def embed_texts(self, texts: Sequence[str]) -> NDArray[np.float64]:
            if self.should_fail:
                raise RuntimeError("Embedding backend unavailable")
            return super().embed_texts(texts)

    embedder = FlakyEmbedder()
    searcher = HybridCatalogSearch(embedder, entries=v1_entries, index_version="v1")

    embedder.should_fail = True
    with pytest.raises(RuntimeError, match="unavailable"):
        searcher.swap_index(
            [CatalogEntry(doc_id="broken_v2", title="V2", content="New entry.")],
            version="v2",
        )

    # Previous v1 index must remain intact after failed swap
    assert searcher.index_version == "v1"
    assert searcher.swap_count == 0
    assert searcher.num_docs == 1
    assert searcher.search("stable", top_k=1)[0].doc_id == "stable_v1"

    # Duplicate doc_id during swap must also preserve previous state
    embedder.should_fail = False
    with pytest.raises(ValueError, match="Duplicate"):
        searcher.swap_index(
            [
                CatalogEntry(doc_id="dup", title="1", content="First"),
                CatalogEntry(doc_id="dup", title="2", content="Second"),
            ],
            version="v2-bad",
        )
    assert searcher.index_version == "v1"
    assert searcher.swap_count == 0


# ---------------------------------------------------------------------------
# Etapa 5: Evaluación Científica (Recall@k, MRR) y Benchmark Ablation
# ---------------------------------------------------------------------------


def test_stage5_recall_and_mrr_metrics_edge_cases() -> None:
    # Session 4 Slide 5 example: deduplicate BEFORE slicing [:k]
    # Q1: retrieved=["d1", "d1", "d2", "d3"], relevant={"d1", "d3"}, k=3 -> unique[:3]=["d1", "d2", "d3"]
    assert deduplicate_doc_ids(["d1", "d1", "d2", "d3"]) == ["d1", "d2", "d3"]
    assert compute_recall_at_k(["d1", "d1", "d2", "d3"], {"d1", "d3"}, k=3) == pytest.approx(1.0)
    # RR counts ONLY first hit (1/1 = 1.0, never 1/1 + 1/3)
    assert compute_reciprocal_rank(["d1", "d1", "d2", "d3"], {"d1", "d3"}, k=3) == pytest.approx(1.0)

    # Q2: retrieved=["d9", "d4", "d5", "d6"], relevant={"d4", "d5"}, k=3 -> RR = 1/2 = 0.5
    assert compute_recall_at_k(["d9", "d4", "d5", "d6"], {"d4", "d5"}, k=3) == pytest.approx(1.0)
    assert compute_reciprocal_rank(["d9", "d4", "d5", "d6"], {"d4", "d5"}, k=3) == pytest.approx(0.5)

    # Edge cases: empty relevant set or k <= 0 never raise ZeroDivisionError or produce NaN
    assert compute_recall_at_k(["d1"], set(), k=3) == 0.0
    assert compute_reciprocal_rank(["d1"], set(), k=3) == 0.0
    assert compute_recall_at_k(["d1"], {"d1"}, k=0) == 0.0
    assert compute_reciprocal_rank(["d1"], {"d1"}, k=-2) == 0.0


def test_stage5_evaluate_retrieval_skips_empty_qrels_and_detects_metric_tradeoff() -> None:
    # Session 4 Slide 3: Retriever Alfa (high recall, low MRR) vs Retriever Beta (MRR=1.0, low recall)
    alfa_results = {
        "Q1": ["n1", "A", "B", "C", "D"],
        "Q2": ["n1", "n2", "n3", "n4", "X"],
        "Q_empty": ["A"],
    }
    beta_results = {
        "Q1": ["A", "n1", "n2", "n3", "n4"],
        "Q2": ["X", "n1", "n2", "n3", "n4"],
        "Q_empty": ["X"],
    }
    eval_cases = [
        ("Q1", {"A", "B", "C", "D"}),
        ("Q2", {"X"}),
        ("Q_empty", set()),
    ]

    def _make_search_fn(mapping: dict[str, list[str]]) -> Any:
        def _fn(query: str, limit: int) -> list[Any]:
            return [
                SearchHit(
                    doc_id=doc_id,
                    chunk_id=f"{doc_id}#c0",
                    score=1.0 / idx,
                    rank=idx,
                    text=doc_id,
                    retriever="hybrid",
                )
                for idx, doc_id in enumerate(mapping[query][:limit], start=1)
            ]

        return _fn

    alfa_metrics = evaluate_retrieval(eval_cases, _make_search_fn(alfa_results), k=5)
    beta_metrics = evaluate_retrieval(eval_cases, _make_search_fn(beta_results), k=5)

    assert alfa_metrics.num_queries == 2
    assert alfa_metrics.skipped_queries == 1
    assert alfa_metrics.recall_at_k == pytest.approx(1.0)
    assert alfa_metrics.mrr == pytest.approx((0.5 + 0.2) / 2.0)  # 0.35

    assert beta_metrics.num_queries == 2
    assert beta_metrics.skipped_queries == 1
    assert beta_metrics.mrr == pytest.approx(1.0)
    assert beta_metrics.recall_at_k == pytest.approx((0.25 + 1.0) / 2.0)  # 0.625


def test_stage5_benchmark_hybrid_rrf_outperforms_bm25_and_dense() -> None:
    # Realistic 10-doc catalog mixing exact technical IDs (BM25 domain) and paraphrases (Dense domain)
    entries = [
        CatalogEntry(
            doc_id="doc_err_429",
            title="ERR_QUOTA_429 Recovery",
            content="Handle ERR_QUOTA_429 rate limits using Retry-After and jitter.",
        ),
        CatalogEntry(
            doc_id="doc_err_503",
            title="HTTP 503 Outage",
            content="Handle upstream server unavailable incidents cleanly.",
        ),
        CatalogEntry(
            doc_id="doc_err_502",
            title="HTTP 502 Gateway",
            content="Handle reverse proxy bad gateway glitches safely.",
        ),
        CatalogEntry(
            doc_id="doc_err_400",
            title="HTTP 400 Validation",
            content="Fail fast on permanent client payload schema faults.",
        ),
        CatalogEntry(
            doc_id="doc_rfc_9110",
            title="RFC9110 Idempotency",
            content="RFC9110 defines idempotent HTTP methods for safe retries.",
        ),
        CatalogEntry(
            doc_id="doc_kv_cache",
            title="Prompt Prefix Cache",
            content="Keep static instructions first so attention key-value tensors stay warm.",
        ),
        CatalogEntry(
            doc_id="doc_lost_middle",
            title="Context Position Effects",
            content="Place critical evidence at the start or end of long prompts.",
        ),
        CatalogEntry(
            doc_id="doc_bm25_core",
            title="Lexical Ranking",
            content="BM25_SATURATED_TF prevents keyword spamming across long manuals.",
        ),
        CatalogEntry(
            doc_id="doc_dense_core",
            title="Vector Cosine Space",
            content="Unit-norm embeddings align inner product search with angular similarity.",
        ),
        CatalogEntry(
            doc_id="doc_sse_utf8",
            title="Streaming Decoders",
            content="Use incremental UTF-8 decoders for split multi-byte emojis.",
        ),
    ]

    # Concept vectors:
    # dim 0: generic_errors (Dense confuses err_503/502/400 above err_429; BM25 nails ERR_QUOTA_429!)
    # dim 1: rfc_networking (Dense puts generic gateway/503/400 higher; BM25 nails RFC9110!)
    # dim 2: kv_cache (semantic paraphrase has 0 lexical overlap with doc_kv_cache)
    # dim 3: lost_in_middle (semantic paraphrase has 0 lexical overlap with doc_lost_middle)
    # dim 4: bm25_exact_token
    # dim 5: dense_semantics
    # dim 6: sse_streaming
    # dim 7: fallback
    embedder = ScriptedConceptEmbedder(
        phrase_vectors={
            # Error cluster: err_503, err_502, err_400 align closely with generic error/rfc queries,
            # while err_429 and rfc_9110 sit off-axis in passage space (DPR misses exact IDs).
            "upstream server": [1.0, 0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "reverse proxy": [0.95, 0.30, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "permanent client": [0.90, 0.20, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "retry-after": [0.50, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.80],
            "idempotent http": [0.10, 0.45, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85],
            # Semantic paraphrases (zero lexical overlap with queries)
            "key-value tensors": [0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "start or end of long prompts": [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
            # Mixed query targets
            "keyword spamming": [0.0, 0.0, 0.0, 0.0, 0.3, 0.0, 0.0, 0.9],
            "angular similarity": [0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0],
            "incremental utf-8": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0],
        },
        query_vectors={
            "err_quota_429": [1.0, 0.10, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "rfc9110": [0.25, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "reusing precomputed prefix states": [0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "u-shaped attention degradation": [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
            "bm25_saturated_tf semantic retrieval": [0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0],
        },
        dim=8,
    )

    searcher = HybridCatalogSearch(embedder, entries=entries, chunk_size=300, overlap=30)

    eval_cases = [
        # Lexical exact-ID queries (BM25 dominates; Dense misses top-3)
        ("ERR_QUOTA_429", {"doc_err_429"}),
        ("RFC9110", {"doc_rfc_9110"}),
        # Semantic paraphrase queries with zero exact token match (Dense dominates; BM25 gets 0)
        ("reusing precomputed prefix states", {"doc_kv_cache"}),
        ("u-shaped attention degradation", {"doc_lost_middle"}),
        # Mixed multi-document query needing BOTH lexical and semantic hits
        ("BM25_SATURATED_TF semantic retrieval", {"doc_bm25_core", "doc_dense_core"}),
    ]

    results = searcher.benchmark(eval_cases, k=3)
    bm25_m = results["bm25"]
    dense_m = results["dense"]
    hybrid_m = results["hybrid"]

    assert set(results.keys()) == {"bm25", "dense", "hybrid"}
    assert bm25_m.num_queries == 5
    # Verify neither individual retriever dominates all query types
    assert bm25_m.recall_at_k < 1.0
    assert dense_m.recall_at_k < 1.0
    # Hybrid RRF strictly beats both BM25 and Dense individually in BOTH Recall@3 and MRR
    assert hybrid_m.recall_at_k > bm25_m.recall_at_k
    assert hybrid_m.recall_at_k > dense_m.recall_at_k
    assert hybrid_m.mrr > bm25_m.mrr
    assert hybrid_m.mrr > dense_m.mrr
    assert hybrid_m.recall_at_k == pytest.approx(1.0)
    assert hybrid_m.mrr >= 0.9
