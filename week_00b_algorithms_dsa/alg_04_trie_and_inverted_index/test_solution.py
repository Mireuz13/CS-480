"""Suite determinista pytest para alg_04: Trie de Prefijos e Índice Invertido.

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
PrefixTrie = mod.PrefixTrie
InvertedIndex = mod.InvertedIndex


def test_trie_insert_and_exact_search_distinguishes_prefixes() -> None:
    trie = PrefixTrie()
    trie.insert("agent")
    trie.insert("agentic")
    trie.insert("rag")

    assert trie.search("agent") is True
    assert trie.search("agentic") is True
    assert trie.search("rag") is True
    assert trie.search("age") is False
    assert trie.search("ra") is False
    assert trie.search("") is False
    assert trie.search("unknown") is False


def test_trie_autocomplete_lexicographic_order_and_limit() -> None:
    trie = PrefixTrie()
    for word in ["ranker", "rag", "rate_limit", "rag_eval", "rerank", "rag"]:
        trie.insert(word)

    assert trie.autocomplete("ra", limit=3) == ["rag", "rag_eval", "ranker"]
    assert trie.autocomplete("ra", limit=10) == ["rag", "rag_eval", "ranker", "rate_limit"]
    assert trie.autocomplete("zzz", limit=5) == []
    assert trie.autocomplete("ra", limit=0) == []
    assert trie.autocomplete("", limit=2) == ["rag", "rag_eval"]


def test_trie_validation_errors() -> None:
    trie = PrefixTrie()
    with pytest.raises(ValueError):
        trie.insert("")
    with pytest.raises(ValueError):
        trie.autocomplete("a", limit=-1)
    with pytest.raises(ValueError):
        trie.autocomplete("a", limit=True)


def test_inverted_index_sorted_postings_and_dedup_within_document() -> None:
    idx = InvertedIndex()
    # Inserción desordenada a propósito para verificar ordenamiento de posting lists.
    idx.add_document("doc_3", "Agent loop with BM25 and agent memory")
    idx.add_document("doc_1", "BM25 hybrid retrieval")
    idx.add_document("doc_2", "Vector search and BM25 rerank")

    assert idx.posting_list("BM25") == ["doc_1", "doc_2", "doc_3"]
    assert idx.posting_list("agent") == ["doc_3"]
    assert idx.posting_list("missing") == []


def test_inverted_index_search_and_two_pointer_intersection() -> None:
    idx = InvertedIndex()
    idx.add_document("d1", "bm25 vector hybrid search")
    idx.add_document("d2", "bm25 rerank agent")
    idx.add_document("d3", "hybrid search rerank bm25")
    idx.add_document("d4", "pure vector embedding")

    assert idx.search_and(["BM25", "Hybrid"]) == ["d1", "d3"]
    assert idx.search_and(["bm25", "rerank", "hybrid"]) == ["d3"]
    assert idx.search_and(["bm25", "nonexistent"]) == []
    assert idx.search_and([]) == []
    assert idx.search_and(["bm25", "   "]) == []


def test_inverted_index_search_or_union() -> None:
    idx = InvertedIndex()
    idx.add_document("d3", "graph rag")
    idx.add_document("d1", "trie autocomplete")
    idx.add_document("d2", "rag retrieval")

    assert idx.search_or(["trie", "rag"]) == ["d1", "d2", "d3"]
    assert idx.search_or(["missing", "RAG"]) == ["d2", "d3"]
    assert idx.search_or(["missing"]) == []
    assert idx.search_or([]) == []


def test_inverted_index_reindexing_document_cleans_old_postings() -> None:
    idx = InvertedIndex()
    idx.add_document("doc_a", "legacy keyword obsolete")
    idx.add_document("doc_b", "legacy stable")
    assert idx.search_and(["legacy"]) == ["doc_a", "doc_b"]

    # Re-indexamos doc_a sin "legacy".
    idx.add_document("doc_a", "modern neural reranker")
    assert idx.search_and(["legacy"]) == ["doc_b"]
    assert idx.posting_list("obsolete") == []
    assert idx.search_and(["modern", "reranker"]) == ["doc_a"]


def test_inverted_index_empty_doc_id_raises_value_error() -> None:
    idx = InvertedIndex()
    with pytest.raises(ValueError):
        idx.add_document("", "some text")
