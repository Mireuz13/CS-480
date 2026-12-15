"""Tests for #53 — Answer With Citations, or Say You Can't."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_053_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SourceDocument = mod.SourceDocument
ModelGeneration = mod.ModelGeneration
parse_bracket_citations = mod.parse_bracket_citations
validate_grounded_response = mod.validate_grounded_response
answer_with_citations_or_abstain = mod.answer_with_citations_or_abstain


class _FixedModel:
    def __init__(self, generation: ModelGeneration) -> None:
        self._generation = generation
        self.called = 0

    def generate(self, query: str, docs: Sequence[SourceDocument]) -> ModelGeneration:
        self.called += 1
        return self._generation


def test_parse_bracket_citations_supports_grouped_and_adjacent() -> None:
    assert parse_bracket_citations("Fact [doc_1] and [doc_2][doc_3] plus [doc_1, doc_4].") == [
        "doc_1",
        "doc_2",
        "doc_3",
        "doc_4",
    ]


def test_accepts_grounded_answer_with_single_and_grouped_valid_citations() -> None:
    docs = [
        SourceDocument("doc_1", "Plan Pro cuesta 29 USD."),
        SourceDocument("doc_2", "Soporte responde en 4 horas."),
    ]
    model = _FixedModel(
        ModelGeneration(
            answer="Plan Pro cuesta 29 USD y soporte en 4h [doc_1, doc_2].",
            abstained=False,
        )
    )
    res = answer_with_citations_or_abstain("precio y soporte", docs, model)
    assert not res.abstained
    assert not res.blocked_ungrounded
    assert res.citations == ("doc_1", "doc_2")
    assert res.error_code is None


def test_empty_context_short_circuits_to_abstention_without_calling_model() -> None:
    model = _FixedModel(ModelGeneration("Guess [doc_1]", abstained=False))
    res = answer_with_citations_or_abstain("sla?", [], model)
    assert res.abstained is True
    assert not res.blocked_ungrounded
    assert res.error_code == "no_context"
    assert model.called == 0


def test_blocks_ungrounded_missing_citations_or_phantom_ids() -> None:
    docs = [SourceDocument("doc_1", "Only doc 1.")]

    uncited_model = _FixedModel(ModelGeneration("La cuota es 50 GB.", abstained=False))
    res_uncited = answer_with_citations_or_abstain("cuota?", docs, uncited_model)
    assert res_uncited.abstained is True
    assert res_uncited.blocked_ungrounded is True
    assert res_uncited.error_code == "missing_citations"
    assert res_uncited.citations == ()

    phantom_model = _FixedModel(
        ModelGeneration("La cuota es 50 GB [doc_1, doc_99].", abstained=False)
    )
    res_phantom = answer_with_citations_or_abstain("cuota?", docs, phantom_model)
    assert res_phantom.abstained is True
    assert res_phantom.blocked_ungrounded is True
    assert res_phantom.error_code == "phantom_citations"


def test_model_explicit_abstention_passes_through_cleanly() -> None:
    docs = [SourceDocument("doc_1", "Manual de impresoras.")]
    model = _FixedModel(
        ModelGeneration(
            answer="",
            abstained=True,
            abstention_reason="No menciona vacaciones",
        )
    )
    res = answer_with_citations_or_abstain("vacaciones?", docs, model)
    assert res.abstained is True
    assert not res.blocked_ungrounded
    assert "No menciona vacaciones" in res.answer


def test_validate_empty_non_abstained_and_invalid_inputs() -> None:
    out = validate_grounded_response(ModelGeneration("   ", abstained=False), {"doc_1"})
    assert not out.valid
    assert out.error_code == "empty_answer"

    model = _FixedModel(ModelGeneration("", abstained=True))
    with pytest.raises(ValueError):
        answer_with_citations_or_abstain("   ", [SourceDocument("d", "t")], model)
    with pytest.raises(ValueError):
        answer_with_citations_or_abstain(
            "q", [SourceDocument("d", "t")], model, default_abstention=""
        )


@pytest.mark.live
def test_live_cited_generation_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live cited answer test")
    assert True
