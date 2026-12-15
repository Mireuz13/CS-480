"""Suite determinista pytest para #40: Build BM25 From Scratch.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import math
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
BM25Result = mod.BM25Result
BM25Index = mod.BM25Index
tokenize = mod.tokenize


def test_exact_bm25_formula_matches_hand_calculation() -> None:
    docs = {
        "d1": "rag retriever faiss",          # dl = 3
        "d2": "rag rag bm25 retriever index",  # dl = 5
        "d3": "other unrelated topic here",    # dl = 4
    }
    # avgdl = (3 + 5 + 4) / 3 = 4.0
    idx = BM25Index(k1=1.5, b=0.75).fit(docs)
    assert len(idx) == 3
    assert idx.avgdl == pytest.approx(4.0, abs=1e-12)

    expected_idf_rag = math.log(1.0 + (3 - 2 + 0.5) / (2 + 0.5))
    expected_idf_bm25 = math.log(1.0 + (3 - 1 + 0.5) / (1 + 0.5))
    assert idx.idf("RAG") == pytest.approx(expected_idf_rag, abs=1e-12)
    assert idx.idf("bm25") == pytest.approx(expected_idf_bm25, abs=1e-12)

    # Query "rag bm25" sobre d2 (dl=5, tf_rag=2, tf_bm25=1)
    norm_factor = 1.0 - 0.75 + 0.75 * (5.0 / 4.0)
    term_rag = expected_idf_rag * (2 * 2.5) / (2 + 1.5 * norm_factor)
    term_bm25 = expected_idf_bm25 * (1 * 2.5) / (1 + 1.5 * norm_factor)
    assert idx.score("d2", "rag bm25") == pytest.approx(term_rag + term_bm25, abs=1e-12)


def test_tf_saturation_bounds_keyword_spam() -> None:
    # Sesión 3 OpenMAIC: k1=1.5 limita el aporte asintótico a (k1 + 1) = 2.5x respecto a tf=1
    docs = [
        ("once", "kubernetes " + " ".join(f"w{i}" for i in range(19))),
        ("spam", " ".join(["kubernetes"] * 20)),
        ("other", " ".join(f"x{i}" for i in range(20))),
    ]
    idx = BM25Index(k1=1.5, b=0.75).fit(docs)
    s_once = idx.score("once", "kubernetes")
    s_spam = idx.score("spam", "kubernetes")

    assert s_spam > s_once > 0.0
    # Con TF lineal s_spam / s_once sería 20.0; BM25 satura estrictamente debajo de (k1 + 1) = 2.5
    assert (s_spam / s_once) < 2.5


def test_length_normalization_prefers_concise_document_over_bloated_one() -> None:
    docs = {
        "concise": "deploy kubernetes pod",
        "bloated": "deploy kubernetes pod " + " ".join(f"filler{i}" for i in range(40)),
        "filler": "unrelated documentation",
    }
    idx = BM25Index(k1=1.5, b=0.75).fit(docs)
    results = idx.search("deploy kubernetes", k=2)
    assert [r.doc_id for r in results] == ["concise", "bloated"]
    assert results[0].score > results[1].score


def test_stabilized_idf_remains_positive_when_df_exceeds_half_corpus() -> None:
    # Escenario de Sesión 3 Slide 5: N=10, df=8 -> IDF con ln(1 + ...) debe ser > 0
    docs = {f"d{i}": ("api endpoint" if i < 8 else "database") for i in range(10)}
    idx = BM25Index().fit(docs)

    idf_api = idx.idf("api")
    expected = math.log(1.0 + (10 - 8 + 0.5) / (8 + 0.5))
    assert idf_api > 0.0
    assert idf_api == pytest.approx(expected, abs=1e-12)


def test_exact_entity_and_error_code_matching() -> None:
    # Motivado por Paper 02 RAG (FEVER entity-centric retrieval)
    docs = {
        "log_401": "Error ERR_AUTH_401 token expirado en pod auth-v2",
        "log_409": "Error ERR_AUTH_409 conflicto de sesión en pod auth-v2",
        "log_500": "Error HTTP 500 interno en gateway",
    }
    idx = BM25Index().fit(docs)
    res = idx.search("ERR_AUTH_409 pod", k=3)
    assert res[0].doc_id == "log_409"
    assert res[0].rank == 1


def test_empty_corpus_oov_terms_and_zero_length_documents() -> None:
    empty_idx = BM25Index().fit([])
    assert len(empty_idx) == 0
    assert empty_idx.avgdl == 0.0
    assert empty_idx.idf("rag") == 0.0
    assert empty_idx.search("rag", k=5) == []

    all_empty_docs = BM25Index().fit({"a": "", "b": "   ..."})
    assert all_empty_docs.avgdl == 0.0
    assert all_empty_docs.score("a", "rag") == 0.0
    assert all_empty_docs.search("rag", k=5) == []

    mixed = BM25Index().fit({"empty": "", "real": "vector search faiss"})
    assert mixed.score("empty", "faiss") == 0.0
    assert mixed.score("real", "completely_unknown_oov_token") == 0.0
    assert mixed.idf("completely_unknown_oov_token") == 0.0
    assert mixed.search("completely_unknown_oov_token", k=5) == []
    assert mixed.search("faiss", k=5)[0].doc_id == "real"


def test_deterministic_tie_breaking_and_k_bounds() -> None:
    docs = [
        ("doc_c", "hybrid retrieval"),
        ("doc_a", "hybrid retrieval"),
        ("doc_b", "hybrid retrieval"),
    ]
    idx = BM25Index().fit(docs)

    assert idx.search("hybrid", k=0) == []
    assert idx.search("hybrid", k=-2) == []

    all_res = idx.search("hybrid", k=10)
    assert [r.doc_id for r in all_res] == ["doc_a", "doc_b", "doc_c"]
    assert [r.rank for r in all_res] == [1, 2, 3]
    assert all_res[0].score == pytest.approx(all_res[1].score, abs=1e-12)


def test_tokenize_and_validation_errors() -> None:
    assert tokenize("Error ERR_AUTH_409 en Pod-v2!") == [
        "error",
        "err_auth_409",
        "en",
        "pod",
        "v2",
    ]
    with pytest.raises(ValueError):
        BM25Index(k1=-0.1)
    with pytest.raises(ValueError):
        BM25Index(b=1.5)
    with pytest.raises(ValueError):
        BM25Index().fit([("d1", "uno"), ("d1", "dos")])
    with pytest.raises(KeyError):
        BM25Index().fit({"d1": "uno"}).score("missing", "uno")
