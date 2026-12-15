"""Suite determinista pytest para #75: Rewrite the Query Before You Search."""
from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Sequence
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
RewrittenQueryPlan = mod.RewrittenQueryPlan
extract_protected_identifiers = mod.extract_protected_identifiers
rewrite_query_plan = mod.rewrite_query_plan
search_with_rewrites = mod.search_with_rewrites


class _ScriptedRewriter:
    def __init__(self, responses: Sequence[str]) -> None:
        self._responses = list(responses)
        self.seen_history: list[tuple[str, str]] = []

    def rewrite(self, query: str, history: Sequence[tuple[str, str]]) -> Sequence[str]:
        self.seen_history = list(history)
        return self._responses


def test_extract_protected_identifiers_keeps_order_and_dedupes() -> None:
    text = "Falla ERR_QUOTA_429 en HTTP-429 al migrar v2.1.0 y repetir ERR_QUOTA_429."
    assert extract_protected_identifiers(text) == ["ERR_QUOTA_429", "HTTP-429", "v2.1.0"]


def test_rewrite_plan_reinjects_dropped_technical_identifier() -> None:
    rewriter = _ScriptedRewriter(
        [
            "politica de reintentos por error de cuota en api",
            "POLITICA de reintentos por error de cuota en api",
        ]
    )
    history = [("user", "Estamos depurando el gateway de pagos v2.4.1")]
    plan = rewrite_query_plan("¿cómo resuelvo ERR_QUOTA_429 ahí?", history, rewriter)

    assert isinstance(plan, RewrittenQueryPlan)
    assert plan.preserved_identifiers == ("ERR_QUOTA_429",)
    assert "ERR_QUOTA_429" in plan.standalone_query
    # Case-insensitive dedupe collapsed the two identical rewrites into one, plus original fallback
    assert len(plan.variants) == 2
    assert rewriter.seen_history == history


def test_rewrite_plan_falls_back_to_original_when_rewriter_returns_empty() -> None:
    rewriter = _ScriptedRewriter(["   ", ""])
    plan = rewrite_query_plan("límite de tokens MP-04", [], rewriter)
    assert plan.standalone_query == "límite de tokens MP-04"
    assert plan.variants == ("límite de tokens MP-04",)


def test_rewrite_plan_respects_max_variants_limit() -> None:
    rewriter = _ScriptedRewriter(["q1", "q2", "q3", "q4", "q5"])
    plan = rewrite_query_plan("original", [], rewriter, max_variants=3)
    assert plan.variants == ("q1", "q2", "q3")


def test_search_with_rewrites_fuses_ranks_via_rrf_and_deduplicates_per_variant() -> None:
    rewriter = _ScriptedRewriter(
        [
            "configurar timeout gateway",
            "tiempo espera maximo proxy",
        ]
    )

    def fake_search(q: str) -> Sequence[str]:
        if "timeout" in q:
            return ["doc_timeout", "doc_timeout", "doc_retry"]
        if "tiempo espera" in q:
            return ["doc_timeout", "doc_proxy"]
        return ["doc_fallback"]

    fused = search_with_rewrites(
        "¿cómo subo eso?",
        [("user", "El gateway tarda mucho")],
        rewriter,
        fake_search,
        top_k=3,
        rrf_k=60,
    )
    assert fused[0][0] == "doc_timeout"
    # doc_timeout appears once per variant (rank 1 twice => 2/61) despite duplicate in first list
    assert fused[0][1] == pytest.approx(2.0 / 61.0)


@pytest.mark.parametrize("bad_query", ["", "   \n\t"])
def test_invalid_query_or_args_raise_value_error(bad_query: str) -> None:
    rewriter = _ScriptedRewriter(["x"])
    with pytest.raises(ValueError):
        rewrite_query_plan(bad_query, [], rewriter)
    with pytest.raises(ValueError):
        rewrite_query_plan("ok", [], rewriter, max_variants=0)
    with pytest.raises(ValueError):
        search_with_rewrites("ok", [], rewriter, lambda _q: [], top_k=-1)


@pytest.mark.live
def test_live_query_rewrite_with_llm() -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("Set OPENAI_API_KEY to run live query rewrite test.")
    pytest.skip("Live rewrite test requires external API call.")
