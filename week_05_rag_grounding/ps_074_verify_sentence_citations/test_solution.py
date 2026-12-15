"""Tests for #74 — Per-Sentence Citation and Entailment Verifier."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_074_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
split_sentences = mod.split_sentences
is_abstention_or_boilerplate = mod.is_abstention_or_boilerplate
verify_sentence_citations = mod.verify_sentence_citations


class _KeywordEntailmentChecker:
    """Offline deterministic NLI surrogate verifying all key terms appear in joint evidence."""

    def __init__(self, required_terms_by_claim_substr: dict[str, list[str]]) -> None:
        self._rules = required_terms_by_claim_substr

    def is_supported(self, claim: str, combined_evidence: str) -> bool:
        ev = combined_evidence.lower()
        for substr, reqs in self._rules.items():
            if substr.lower() in claim.lower():
                return all(req.lower() in ev for req in reqs)
        return False


def test_split_sentences_preserves_versions_decimals_abbrevs_and_urls() -> None:
    text = (
        "Según la v1.2 de la API (ej. https://api.v1.acme.com/users), "
        "el límite es 60.5 req/min [doc_1]. No hay datos suficientes."
    )
    parts = split_sentences(text)
    assert len(parts) == 2
    assert "v1.2" in parts[0] and "https://api.v1.acme.com/users" in parts[0]
    assert parts[1] == "No hay datos suficientes."


def test_joint_multi_citation_sentence_passes_and_phantom_sentence_fails() -> None:
    """Matches Slide 5 sanity check: doc_a + doc_b supports S1; [doc_c] fails S2."""
    retrieved = {
        "doc_a": "La API v2.1 usa tokens JWT.",
        "doc_b": "Los tokens expiran en 15 minutos.",
    }
    checker = _KeywordEntailmentChecker(
        {
            "tokens JWT": ["jwt", "15 minutos"],
            "/refresh": ["/refresh"],
        }
    )
    answer = (
        "La API v2.1 utiliza tokens JWT que expiran en 15 minutos [doc_a][doc_b]. "
        "Para renovar el token debes llamar a /refresh [doc_c]."
    )
    report = verify_sentence_citations(answer, retrieved, checker)
    assert not report.all_passed
    assert report.factual_sentence_count == 2
    assert report.supported_factual_count == 1
    assert math.isclose(report.support_ratio, 0.5)
    assert report.sentence_results[0].status == "supported"
    assert report.sentence_results[0].cited_ids == ("doc_a", "doc_b")
    assert report.sentence_results[1].status == "phantom_citation"
    assert report.phantom_citations == ("doc_c",)


def test_detects_plausible_but_not_supported_claim_with_real_doc_id() -> None:
    """Paper 03 Table 6 failure mode: real cited doc_id, but claim contradicts/extrudes beyond passage."""
    retrieved = {
        "doc_1": "Sam Harris wrote the essay Lying in 2011.",
        "doc_2": "El soporte responde en menos de 4 horas.",
    }
    checker = _KeywordEntailmentChecker(
        {
            "29 USD": ["29 usd"],
            "The Lie": ["the lie"],
        }
    )
    answer = "Sam Harris escribió The Lie [doc_1]. El soporte responde en 4h [doc_2]."
    # Let claim2 also pass:
    checker._rules["4h"] = ["4 horas"]
    report = verify_sentence_citations(answer, retrieved, checker)
    assert not report.all_passed
    assert report.sentence_results[0].status == "unsupported_claim"
    assert report.sentence_results[1].status == "supported"
    assert math.isclose(report.support_ratio, 0.5)


def test_missing_citation_fails_while_abstention_sentence_does_not_penalize() -> None:
    retrieved = {"doc_1": "El puerto es 6379."}
    checker = _KeywordEntailmentChecker({"6379": ["6379"]})

    good_with_abstention = (
        "El servicio escucha en el puerto 6379 [doc_1]. No tengo evidencia sobre TLS."
    )
    ok_rep = verify_sentence_citations(good_with_abstention, retrieved, checker)
    assert ok_rep.all_passed
    assert ok_rep.factual_sentence_count == 1
    assert ok_rep.sentence_results[1].status == "abstention"

    bad_uncited = "El servicio escucha en el puerto 6379 [doc_1]. Reinicia cada lunes."
    fail_rep = verify_sentence_citations(bad_uncited, retrieved, checker)
    assert not fail_rep.all_passed
    assert fail_rep.factual_sentence_count == 2
    assert fail_rep.sentence_results[1].status == "missing_citation"


def test_blank_answer_raises_value_error() -> None:
    checker = _KeywordEntailmentChecker({})
    with pytest.raises(ValueError):
        verify_sentence_citations("   ", {"d1": "x"}, checker)


@pytest.mark.live
def test_live_entailment_verifier_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live NLI verification")
    assert True
