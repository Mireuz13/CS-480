"""Tests for #77 — Multi-Hop Two-Document Question Answering."""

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
    module_name = f"ps_077_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
HopDocument = mod.HopDocument
BridgePlan = mod.BridgePlan
MultiHopSynthesis = mod.MultiHopSynthesis
run_two_hop_qa = mod.run_two_hop_qa


class _TwoHopRetriever:
    def __init__(self, index: dict[str, list[HopDocument]]) -> None:
        self._index = index
        self.calls: list[str] = []

    def search(self, query: str, top_k: int) -> Sequence[HopDocument]:
        self.calls.append(query)
        return self._index.get(query, [])[:top_k]


class _MockReasoner:
    def __init__(
        self,
        bridge: BridgePlan | None,
        synthesis: MultiHopSynthesis | None = None,
    ) -> None:
        self._bridge = bridge
        self._synthesis = synthesis or MultiHopSynthesis("N/A", (), True)

    def extract_bridge(self, question: str, hop1_docs: Sequence[HopDocument]) -> BridgePlan | None:
        return self._bridge

    def synthesize(self, question: str, all_docs: Sequence[HopDocument]) -> MultiHopSynthesis:
        return self._synthesis


def test_resolves_two_hop_bridge_across_disjoint_documents() -> None:
    q = "¿Qué base de datos usa el proyecto del ganador del premio Horizon 2024?"
    retriever = _TwoHopRetriever(
        {
            q: [HopDocument("doc_a", "Lucía Vega ganó el premio Horizon 2024.", 0.91)],
            "proyecto Lucía Vega base de datos": [
                HopDocument("doc_b", "El proyecto Aurora de Lucía Vega corre sobre ClickHouse.", 0.95)
            ],
        }
    )
    reasoner = _MockReasoner(
        BridgePlan(bridge_entity="Lucía Vega", followup_query="proyecto Lucía Vega base de datos"),
        MultiHopSynthesis(
            answer="Lucía Vega ganó Horizon 2024 [doc_a] y su proyecto Aurora usa ClickHouse [doc_b].",
            cited_doc_ids=("doc_a", "doc_b"),
        ),
    )
    res = run_two_hop_qa(q, retriever, reasoner)
    assert not res.abstained
    assert res.bridge_entity == "Lucía Vega"
    assert res.hop1_doc_ids == ("doc_a",)
    assert res.hop2_doc_ids == ("doc_b",)
    assert res.cited_doc_ids == ("doc_a", "doc_b")


def test_blocks_duplicate_hop2_query_loop_and_requires_two_distinct_docs() -> None:
    q = "Original query?"
    retriever = _TwoHopRetriever({q: [HopDocument("doc_a", "Only one doc", 0.9)]})
    # Reasoner lazily repeats same query ignoring case/spaces
    dup_reasoner = _MockReasoner(BridgePlan("x", "  original   query? "))
    res_dup = run_two_hop_qa(q, retriever, dup_reasoner)
    assert res_dup.abstained is True
    assert res_dup.abstain_reason == "duplicate_hop2_query_blocked"
    assert len(retriever.calls) == 1

    # Model cites only 1 doc instead of combining both hops
    one_cite_retriever = _TwoHopRetriever(
        {
            q: [HopDocument("doc_a", "A", 0.9)],
            "hop2": [HopDocument("doc_b", "B", 0.9)],
        }
    )
    one_cite_reasoner = _MockReasoner(
        BridgePlan("ent", "hop2"),
        MultiHopSynthesis("Partial [doc_a]", cited_doc_ids=("doc_a",)),
    )
    res_single = run_two_hop_qa(q, one_cite_retriever, one_cite_reasoner, min_distinct_docs=2)
    assert res_single.abstained is True
    assert res_single.abstain_reason == "single_doc_citation_only"


def test_abstains_cleanly_on_missing_bridge_or_empty_hop1() -> None:
    res_empty = run_two_hop_qa("q?", _TwoHopRetriever({}), _MockReasoner(None))
    assert res_empty.abstained and res_empty.abstain_reason == "hop1_empty"

    res_no_bridge = run_two_hop_qa(
        "q?",
        _TwoHopRetriever({"q?": [HopDocument("d1", "No entity", 0.5)]}),
        _MockReasoner(None),
    )
    assert res_no_bridge.abstained and res_no_bridge.abstain_reason == "no_bridge_found"

    with pytest.raises(ValueError):
        run_two_hop_qa("  ", _TwoHopRetriever({}), _MockReasoner(None))


@pytest.mark.live
def test_live_multi_hop_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live multi-hop test")
    assert True
