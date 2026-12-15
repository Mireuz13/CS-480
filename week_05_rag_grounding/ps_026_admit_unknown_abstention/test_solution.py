"""Tests for #26 — Calibrated Abstention Engine (Self-RAG Critique Gate)."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_026_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
CritiqueWeights = mod.CritiqueWeights
PassageCandidate = mod.PassageCandidate
compute_segment_score = mod.compute_segment_score
filter_and_rank_candidates = mod.filter_and_rank_candidates
decide_with_abstention = mod.decide_with_abstention


class _MockRetriever:
    def __init__(self, docs: dict[str, list[tuple[str, str]]]) -> None:
        self._docs = docs
        self.calls: list[str] = []

    def retrieve(self, query: str) -> Sequence[tuple[str, str]]:
        self.calls.append(query)
        return self._docs.get(query, [])


class _MockCritic:
    def __init__(
        self,
        ret_probs: dict[str, float],
        candidates: dict[tuple[str, str], PassageCandidate],
    ) -> None:
        self._ret_probs = ret_probs
        self._candidates = candidates

    def retrieval_probability(self, query: str) -> float:
        return self._ret_probs[query]

    def evaluate_passage(self, query: str, doc_id: str, passage: str) -> PassageCandidate:
        return self._candidates[(query, doc_id)]


class _MockDirectGen:
    def __init__(self, responses: dict[str, str]) -> None:
        self._responses = responses
        self.calls: list[str] = []

    def generate_direct(self, query: str) -> str:
        self.calls.append(query)
        return self._responses[query]


def test_retrieve_no_skips_retriever_and_does_not_over_abstain() -> None:
    q = "Escribe un haiku sobre la lluvia"
    retriever = _MockRetriever({q: [("doc_1", "Irrelevant poetry note")]})
    critic = _MockCritic({q: 0.05}, {})
    direct = _MockDirectGen({q: "Lluvia en el cristal,\nsusurro de tarde gris,\nla tierra respira."})

    decision = decide_with_abstention(q, retriever, critic, direct, delta=0.25)
    assert not decision.retrieved_used
    assert not decision.abstained
    assert decision.chosen_doc_id is None
    assert retriever.calls == []
    assert direct.calls == [q]


def test_adjacent_entity_trap_triggers_calibrated_abstention() -> None:
    """Paper 03 Table 10: Senate age passage cannot answer House of Representatives age query."""
    q = "Edad mínima para House of Representatives en EE.UU."
    retriever = _MockRetriever(
        {q: [("doc_senate", "The U.S. Constitution requires age 30 for the U.S. Senate.")]}
    )
    cand = PassageCandidate(
        doc_id="doc_senate",
        passage="The U.S. Constitution requires age 30 for the U.S. Senate.",
        candidate_answer="The Constitution mentions age 30.",
        base_prob=0.82,
        isrel="irrelevant",
        rel_prob=0.10,
        issup="no_support",
        sup_prob=0.05,
        isuse_prob=0.40,
    )
    critic = _MockCritic({q: 0.93}, {(q, "doc_senate"): cand})
    direct = _MockDirectGen({q: "25 years from parametric weights"})

    decision = decide_with_abstention(q, retriever, critic, direct, delta=0.20)
    assert decision.retrieved_used is True
    assert decision.abstained is True
    assert decision.reason == "all_passages_irrelevant"
    assert decision.chosen_doc_id is None
    assert direct.calls == []


def test_strict_support_blocks_partially_supported_half_truth() -> None:
    """Paper 03 Table 6: half-truth mixes verified clause with invented claim."""
    q = "¿Dónde nació Sergei Bodrov?"
    retriever = _MockRetriever({q: [("d1", "Sergei Bodrov is a Russian film director.")]})
    partial = PassageCandidate(
        doc_id="d1",
        passage="Sergei Bodrov is a Russian film director.",
        candidate_answer="Sergei Bodrov is a Russian director born in Moscow.",
        base_prob=0.90,
        isrel="relevant",
        rel_prob=0.95,
        issup="partially_supported",
        sup_prob=0.50,
        isuse_prob=0.80,
    )
    critic = _MockCritic({q: 0.90}, {(q, "d1"): partial})
    direct = _MockDirectGen({})

    strict_res = decide_with_abstention(q, retriever, critic, direct, strict_support=True)
    assert strict_res.abstained is True
    assert strict_res.reason == "insufficient_support"

    relaxed_res = decide_with_abstention(q, retriever, critic, direct, strict_support=False)
    assert not relaxed_res.abstained
    assert relaxed_res.chosen_doc_id == "d1"


def test_empty_retrieval_pool_triggers_no_passages_abstention() -> None:
    q = "¿Cuál es el código interno Z9?"
    decision = decide_with_abstention(
        q,
        _MockRetriever({}),
        _MockCritic({q: 0.95}, {}),
        _MockDirectGen({q: "fallback"}),
        delta=0.2,
    )
    assert decision.abstained is True
    assert decision.reason == "no_passages_retrieved"


def test_segment_score_weights_control_ranking_at_inference_time() -> None:
    """Eq. 4 preference test: higher w_sup rescues fully supported passage over fluent partial."""
    weights = CritiqueWeights(w_rel=1.0, w_sup=2.0, w_use=0.5)
    c_supported = PassageCandidate(
        "doc_good", "evidence", "supported answer [doc_good]", 0.60, "relevant", 0.90, "fully_supported", 0.95, 0.80
    )
    c_no_sup = PassageCandidate(
        "doc_bad", "evidence", "guess", 0.99, "relevant", 0.99, "no_support", 0.0, 0.99
    )
    c_less_rel = PassageCandidate(
        "doc_mid", "evidence", "less relevant", 0.80, "relevant", 0.70, "fully_supported", 0.70, 0.90
    )

    assert math.isclose(compute_segment_score(c_supported, weights), 0.60 + 0.90 + 1.90 + 0.40)
    ranked = filter_and_rank_candidates([c_no_sup, c_less_rel, c_supported], weights)
    assert [r.candidate.doc_id for r in ranked] == ["doc_good", "doc_mid"]


def test_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        decide_with_abstention("  ", _MockRetriever({}), _MockCritic({}, {}), _MockDirectGen({}))
    with pytest.raises(ValueError):
        decide_with_abstention(
            "ok", _MockRetriever({}), _MockCritic({"ok": 0.1}, {}), _MockDirectGen({}), delta=1.5
        )


@pytest.mark.live
def test_live_abstention_engine_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live abstention test")
    assert True
