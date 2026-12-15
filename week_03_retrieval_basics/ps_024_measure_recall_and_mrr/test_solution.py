"""Suite determinista pytest para #24: Measure Retrieval with Recall@k and MRR.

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
RetrievalQueryResult = mod.RetrievalQueryResult
RetrievalEvaluation = mod.RetrievalEvaluation
deduplicate_doc_ids = mod.deduplicate_doc_ids
recall_at_k = mod.recall_at_k
reciprocal_rank = mod.reciprocal_rank
mrr = mod.mrr
evaluate_retrieval = mod.evaluate_retrieval


def test_recall_and_mrr_expose_tradeoff_from_lecture_alpha_vs_beta() -> None:
    # Sesión 4 OpenMAIC Slide 3: Retriever Alfa (todo al fondo) vs Beta (solo el primero)
    alpha = [
        (["n1", "A", "B", "C", "D"], {"A", "B", "C", "D"}),
        (["n1", "n2", "n3", "n4", "X"], {"X"}),
    ]
    beta = [
        (["A", "n1", "n2", "n3", "n4"], {"A", "B", "C", "D"}),
        (["X", "n1", "n2", "n3", "n4"], {"X"}),
    ]

    eval_alpha = evaluate_retrieval(alpha, k_values=[5])
    eval_beta = evaluate_retrieval(beta, k_values=[5])

    assert eval_alpha.recall_at_k[5] == pytest.approx(1.0, abs=1e-12)
    assert eval_alpha.mrr == pytest.approx(0.35, abs=1e-12)  # (1/2 + 1/5) / 2
    assert eval_beta.mrr == pytest.approx(1.0, abs=1e-12)
    assert eval_beta.recall_at_k[5] == pytest.approx(0.625, abs=1e-12)  # (0.25 + 1.0) / 2


def test_duplicate_doc_ids_are_deduplicated_before_top_k_cutoff() -> None:
    # Sesión 4 Slide 5: varios chunks del mismo doc no deben inflar Recall@k ni desplazar a "d3"
    q1 = (["d1", "d1", "d2", "d3"], {"d1", "d3"})
    q2 = (["d9", "d4", "d5", "d6"], {"d4", "d5"})

    assert deduplicate_doc_ids(["d1", "d1", "d2", "d3", "d2"]) == ["d1", "d2", "d3"]
    assert recall_at_k(q1[0], q1[1], k=3) == pytest.approx(1.0, abs=1e-12)
    assert recall_at_k(q2[0], q2[1], k=3) == pytest.approx(1.0, abs=1e-12)

    report = evaluate_retrieval([q1, q2], k_values=[1, 3])
    assert report.recall_at_k[1] == pytest.approx(0.25, abs=1e-12)  # (0.5 + 0.0) / 2
    assert report.recall_at_k[3] == pytest.approx(1.0, abs=1e-12)
    assert report.mrr_at_k[3] == pytest.approx(0.75, abs=1e-12)    # (1.0 + 0.5) / 2


def test_reciprocal_rank_stops_at_first_relevant_hit_only() -> None:
    # Nunca debe sumar 1/2 + 1/3 cuando hay múltiples relevantes
    rr = reciprocal_rank(["miss", "rel_1", "rel_2"], {"rel_1", "rel_2"})
    assert rr == pytest.approx(0.5, abs=1e-12)

    assert reciprocal_rank(["miss", "rel_1"], {"rel_1"}, k=1) == 0.0
    assert reciprocal_rank(["miss", "rel_1"], {"rel_1"}, k=2) == pytest.approx(0.5, abs=1e-12)


def test_empty_queries_list_and_empty_retrieved_handling() -> None:
    empty_eval = evaluate_retrieval([], k_values=[1, 5])
    assert empty_eval.num_queries == 0
    assert empty_eval.evaluated_queries == 0
    assert empty_eval.skipped_empty_relevant == 0
    assert empty_eval.recall_at_k == {1: 0.0, 5: 0.0}
    assert empty_eval.mrr_at_k == {1: 0.0, 5: 0.0}
    assert empty_eval.mrr == 0.0
    assert mrr([]) == 0.0

    # Consulta con retrieved vacío y relevant no vacío debe contar como 0.0
    no_hits = [RetrievalQueryResult(retrieved=[], relevant={"d1", "d2"})]
    res = evaluate_retrieval(no_hits, k_values=[3])
    assert res.evaluated_queries == 1
    assert res.recall_at_k[3] == 0.0
    assert res.mrr == 0.0


def test_batch_evaluation_skips_empty_relevant_without_nan_or_inflation() -> None:
    queries = [
        RetrievalQueryResult(retrieved=["d1", "d2"], relevant={"d1"}),
        RetrievalQueryResult(retrieved=["d3", "d4"], relevant=set()),  # sin ground truth
        RetrievalQueryResult(retrieved=["d5", "d6"], relevant={"d6"}),
    ]
    report = evaluate_retrieval(queries, k_values=[1, 2])
    assert report.num_queries == 3
    assert report.evaluated_queries == 2
    assert report.skipped_empty_relevant == 1
    assert report.recall_at_k[1] == pytest.approx(0.5, abs=1e-12)
    assert report.recall_at_k[2] == pytest.approx(1.0, abs=1e-12)
    assert report.mrr == pytest.approx(0.75, abs=1e-12)
    assert mrr(queries) == pytest.approx(0.75, abs=1e-12)

    all_empty_rel = [([], set()), (["d1"], set())]
    assert mrr(all_empty_rel) == 0.0
    assert evaluate_retrieval(all_empty_rel, k_values=[1]).evaluated_queries == 0


def test_recall_bounded_by_one_and_k_exceeding_retrieved_length() -> None:
    r = recall_at_k(["d1", "d2"], {"d1", "d2", "d3"}, k=50)
    assert r == pytest.approx(2 / 3, abs=1e-12)
    assert 0.0 <= r <= 1.0


def test_single_query_functions_raise_on_empty_relevant() -> None:
    with pytest.raises(ValueError):
        recall_at_k(["d1"], set(), k=1)
    with pytest.raises(ValueError):
        reciprocal_rank(["d1"], set())


@pytest.mark.parametrize("bad_k", [0, -1, -10, True])
def test_invalid_k_raises_value_error(bad_k: int) -> None:
    with pytest.raises(ValueError):
        recall_at_k(["d1"], {"d1"}, k=bad_k)
    with pytest.raises(ValueError):
        reciprocal_rank(["d1"], {"d1"}, k=bad_k)
    with pytest.raises(ValueError):
        mrr([(["d1"], {"d1"})], k=bad_k)
    with pytest.raises(ValueError):
        evaluate_retrieval([(["d1"], {"d1"})], k_values=[1, bad_k])

    with pytest.raises(ValueError):
        evaluate_retrieval([(["d1"], {"d1"})], k_values=[])
