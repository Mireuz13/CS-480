"""Suite determinista pytest para #72: Search by Meaning, Not by Words.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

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
CorpusDocument = mod.CorpusDocument
SearchResult = mod.SearchResult
lexical_search = mod.lexical_search
semantic_search = mod.semantic_search
hybrid_search = mod.hybrid_search
compare_lexical_vs_semantic = mod.compare_lexical_vs_semantic


class _ConceptEmbedder:
    """Embedder determinista que captura sinónimos semánticos pero difumina códigos."""

    def _encode_one(self, text: str) -> NDArray[np.float64]:
        low = text.lower()
        # dim0: bucles/ciclos, dim1: errores http genericos, dim2: kv-cache, dim3: cero
        vec = np.zeros(4, dtype=np.float64)
        if any(w in low for w in ("bucle", "ciclo", "infinito", "iteracion", "loop")):
            vec[0] = 1.0
        if any(w in low for w in ("http", "rate", "timeout", "err_quota_429", "503")):
            vec[1] = 1.0
        if any(w in low for w in ("prefijo", "kv", "cache", "reutilizar")):
            vec[2] = 1.0
        return vec

    def embed_documents(self, texts: Sequence[str]) -> NDArray[np.float64]:
        return np.vstack([self._encode_one(t) for t in texts])

    def embed_query(self, query: str) -> NDArray[np.float64]:
        return self._encode_one(query)


CORPUS = [
    CorpusDocument(
        doc_id="doc_cycles",
        title="Control de Ciclos de Ejecución",
        content="Usa un grafo DFS y límite máximo de iteraciones para frenar un loop sin salida.",
    ),
    CorpusDocument(
        doc_id="doc_429",
        title="Manejo de Errores HTTP",
        content="Ante ERR_QUOTA_429 aplica backoff exponencial con Retry-After.",
    ),
    CorpusDocument(
        doc_id="doc_503",
        title="Manejo de Errores HTTP",
        content="Ante HTTP 503 reintenta contra el servidor secundario.",
    ),
    CorpusDocument(
        doc_id="doc_cache",
        title="Optimización de KV Cache",
        content="Mantén un prefijo estático al inicio del prompt para reutilizar estados.",
    ),
]


def test_semantic_beats_lexical_on_synonym_paraphrase() -> None:
    embedder = _ConceptEmbedder()
    comp = compare_lexical_vs_semantic(
        "bucle infinito en agente",
        CORPUS,
        embedder,
        top_k=1,
    )
    assert comp["lexical"] == []
    assert comp["semantic"] == ["doc_cycles"]
    assert comp["hybrid"] == ["doc_cycles"]


def test_lexical_nails_exact_error_code_while_semantic_ties_cluster() -> None:
    embedder = _ConceptEmbedder()
    lex = lexical_search("ERR_QUOTA_429", CORPUS, top_k=2)
    sem = semantic_search("ERR_QUOTA_429", CORPUS, embedder, top_k=2)

    assert [r.doc_id for r in lex] == ["doc_429"]
    assert lex[0].mode == "lexical"
    assert len(sem) == 2
    assert {r.doc_id for r in sem} == {"doc_429", "doc_503"}


def test_hybrid_search_ranks_exact_and_semantic_winner_first() -> None:
    embedder = _ConceptEmbedder()
    hits = hybrid_search("ERR_QUOTA_429", CORPUS, embedder, top_k=3)
    assert hits[0].doc_id == "doc_429"
    assert hits[0].rank == 1
    assert hits[0].mode == "hybrid"


def test_semantic_search_handles_zero_norm_vectors_without_nan() -> None:
    class _ZeroDocEmbedder(_ConceptEmbedder):
        def embed_documents(self, texts: Sequence[str]) -> NDArray[np.float64]:
            mat = super().embed_documents(texts)
            mat[0, :] = 0.0
            return mat

    hits = semantic_search("bucle infinito", CORPUS, _ZeroDocEmbedder(), top_k=4)
    assert len(hits) == 4
    assert all(np.isfinite(h.score) for h in hits)


def test_zero_norm_query_does_not_raise_or_nan() -> None:
    hits = semantic_search("query sin señal conocida", CORPUS, _ConceptEmbedder(), top_k=2)
    assert len(hits) == 2
    assert [h.doc_id for h in hits] == ["doc_429", "doc_503"]
    assert all(h.score == 0.0 for h in hits)


def test_empty_corpus_and_zero_top_k() -> None:
    embedder = _ConceptEmbedder()
    assert lexical_search("hola", [], top_k=3) == []
    assert semantic_search("hola", [], embedder, top_k=3) == []
    assert hybrid_search("hola", CORPUS, embedder, top_k=0) == []


@pytest.mark.parametrize("bad_k", [-1, True])
def test_invalid_top_k_or_rrf_k_raises_value_error(bad_k: int) -> None:
    embedder = _ConceptEmbedder()
    with pytest.raises(ValueError):
        lexical_search("hola", CORPUS, top_k=bad_k)
    with pytest.raises(ValueError):
        semantic_search("hola", CORPUS, embedder, top_k=bad_k)
    with pytest.raises(ValueError):
        hybrid_search("hola", CORPUS, embedder, top_k=3, rrf_k=0)


def test_dimension_mismatch_raises_value_error() -> None:
    class _BadEmbedder:
        def embed_documents(self, texts: Sequence[str]) -> NDArray[np.float64]:
            return np.ones((len(texts), 3), dtype=np.float64)

        def embed_query(self, query: str) -> NDArray[np.float64]:
            return np.ones(4, dtype=np.float64)

    with pytest.raises(ValueError):
        semantic_search("test", CORPUS, _BadEmbedder(), top_k=2)


@pytest.mark.live
def test_live_semantic_vs_lexical_with_openai_embeddings() -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("Set OPENAI_API_KEY to run live embedding comparison test.")
    pytest.skip("Live embedding comparison requires external API call.")
