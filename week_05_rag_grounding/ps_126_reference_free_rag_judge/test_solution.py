"""Tests for #126 — Reference-Free RAG Triad Judge."""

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
    module_name = f"ps_126_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
split_atomic_claims = mod.split_atomic_claims
evaluate_rag_triad = mod.evaluate_rag_triad


class _DeterministicTriadJudge:
    def __init__(
        self,
        chunk_rel: dict[str, bool],
        supported_claims: set[str],
        answer_rel: float,
    ) -> None:
        self._chunk_rel = chunk_rel
        self._supported = supported_claims
        self._ar = answer_rel

    def is_chunk_relevant(self, query: str, chunk: str) -> bool:
        return self._chunk_rel.get(chunk, False)

    def is_claim_supported(self, claim: str, context: Sequence[str]) -> bool:
        return claim in self._supported

    def score_answer_relevance(self, query: str, answer: str, *, is_abstention: bool) -> float:
        return self._ar


def test_healthy_rag_trace_passes_all_three_axes() -> None:
    chunk = "Redis escucha en TCP 6379."
    ans = "Redis usa el puerto 6379."
    judge = _DeterministicTriadJudge({chunk: True}, {ans}, answer_rel=1.0)
    ev = evaluate_rag_triad("¿Puerto TCP de Redis?", [chunk], ans, judge)
    assert ev.passed is True
    assert not ev.vetoed
    assert ev.diagnosis == "pass"
    assert ev.context_relevance == 1.0
    assert ev.groundedness == 1.0
    assert ev.answer_relevance == 1.0
    assert ev.overall_score == 1.0


def test_parametric_leak_vetoed_even_when_factually_true_in_real_world() -> None:
    """Slide 5 sanity check: Basic transfer limit answered from parametric weights -> vetoed."""
    chunk = "[doc_1] Las cuentas Enterprise tienen un límite diario de 50,000 USD."
    ans = "Las cuentas Basic tienen un límite diario de 2,000 USD."
    judge = _DeterministicTriadJudge({chunk: False}, set(), answer_rel=1.0)
    ev = evaluate_rag_triad("¿Límite diario cuentas Basic?", [chunk], ans, judge)

    assert ev.context_relevance == 0.0
    assert ev.groundedness == 0.0
    assert ev.answer_relevance == 1.0
    assert ev.vetoed is True
    assert ev.passed is False
    assert ev.diagnosis == "parametric_leak"
    assert ev.overall_score < 0.25


def test_atomic_claim_splitting_catches_half_truth_sentence() -> None:
    """Two sentences: S1 supported, S2 hallucinated -> GR = 0.50 -> vetoed."""
    c = "La versión v1.2 cuesta 29 USD."
    ans = "La versión v1.2 cuesta 29 USD. Incluye SLA 24/7 sin costo."
    judge = _DeterministicTriadJudge(
        {c: True},
        {"La versión v1.2 cuesta 29 USD."},
        answer_rel=0.95,
    )
    ev = evaluate_rag_triad("¿Precio de v1.2?", [c], ans, judge, groundedness_veto_threshold=0.8)
    assert math.isclose(ev.groundedness, 0.5)
    assert ev.vetoed is True
    assert ev.unsupported_claims == ("Incluye SLA 24/7 sin costo.",)


def test_faithfully_useless_response_fails_despite_groundedness_one() -> None:
    chunk = "Boris Johnson fue PM de 2019 a 2022."
    ans = "Boris Johnson fue PM entre 2019 y 2022."
    judge = _DeterministicTriadJudge({chunk: False}, {ans}, answer_rel=0.2)
    ev = evaluate_rag_triad("¿Quién fue PM de UK en 2023?", [chunk], ans, judge)
    assert ev.groundedness == 1.0
    assert not ev.vetoed
    assert ev.passed is False
    assert ev.diagnosis == "faithfully_useless"


def test_honest_abstention_vs_false_abstention() -> None:
    irrelevant_c = "Manual de impresoras."
    honest_ans = "No tengo evidencia suficiente en los documentos recuperados para responder."
    judge_empty = _DeterministicTriadJudge({irrelevant_c: False}, set(), answer_rel=0.0)
    ev_honest = evaluate_rag_triad("¿Política de teletrabajo?", [irrelevant_c], honest_ans, judge_empty)
    assert ev_honest.diagnosis == "honest_abstention"
    assert ev_honest.groundedness == 1.0
    assert ev_honest.passed is True

    relevant_c = "Los empleados tienen 2 días de teletrabajo semanal."
    judge_rel = _DeterministicTriadJudge({relevant_c: True}, set(), answer_rel=0.0)
    ev_false = evaluate_rag_triad("¿Política de teletrabajo?", [relevant_c], honest_ans, judge_rel)
    assert ev_false.diagnosis == "false_abstention"
    assert ev_false.passed is False


def test_context_bloat_warning_with_one_good_and_nine_distractors() -> None:
    good = "Puerto SMTP seguro es 465."
    chunks = [good] + [f"Distractor {i}" for i in range(9)]
    ans = "El puerto SMTP seguro es 465."
    judge = _DeterministicTriadJudge({good: True}, {ans}, answer_rel=1.0)
    ev = evaluate_rag_triad("¿Puerto SMTP seguro?", chunks, ans, judge, bloat_threshold=0.35)
    assert math.isclose(ev.context_relevance, 0.1)
    assert "context_bloat_detected" in ev.warnings
    assert ev.diagnosis == "context_bloat"


def test_invalid_inputs_raise_value_error() -> None:
    judge = _DeterministicTriadJudge({}, set(), 0.5)
    with pytest.raises(ValueError):
        evaluate_rag_triad("  ", ["c"], "a", judge)
    with pytest.raises(ValueError):
        evaluate_rag_triad("q", ["c"], "  ", judge)
    with pytest.raises(ValueError):
        evaluate_rag_triad("q", ["c"], "a", judge, groundedness_veto_threshold=1.5)
    assert split_atomic_claims("Version v2.1 costs 9.5 USD.") == ["Version v2.1 costs 9.5 USD."]
