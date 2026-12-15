"""Tests for #08 — Bounded Agentic RAG Pipeline."""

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
    module_name = f"ps_008_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RetrievedChunk = mod.RetrievedChunk
AgentDraft = mod.AgentDraft
reorder_lost_in_middle = mod.reorder_lost_in_middle
extract_cited_doc_ids = mod.extract_cited_doc_ids
run_rag_agent_loop = mod.run_rag_agent_loop


class _MockRetriever:
    def __init__(self, index: dict[str, list[RetrievedChunk]]) -> None:
        self._index = index
        self.queries_seen: list[str] = []

    def retrieve(self, query: str, top_k: int) -> Sequence[RetrievedChunk]:
        self.queries_seen.append(query)
        return self._index.get(query, [])[:top_k]


class _ScriptedModel:
    def __init__(self, drafts: list[AgentDraft]) -> None:
        self._drafts = drafts
        self.seen_contexts: list[list[str]] = []
        self.histories: list[tuple[str, ...]] = []

    def step(
        self,
        user_query: str,
        ordered_context: Sequence[RetrievedChunk],
        history: Sequence[str],
    ) -> AgentDraft:
        self.seen_contexts.append([c.doc_id for c in ordered_context])
        self.histories.append(tuple(history))
        idx = min(len(self.seen_contexts) - 1, len(self._drafts) - 1)
        return self._drafts[idx]


def test_reorder_lost_in_middle_places_best_chunks_at_edges() -> None:
    chunks = [
        RetrievedChunk("d3", "mid", 0.5),
        RetrievedChunk("d1", "best", 0.9),
        RetrievedChunk("d4", "worst", 0.3),
        RetrievedChunk("d2", "second", 0.8),
        RetrievedChunk("d5", "lowest", 0.1),
    ]
    ordered = reorder_lost_in_middle(chunks)
    assert [c.doc_id for c in ordered] == ["d1", "d3", "d5", "d4", "d2"]
    assert reorder_lost_in_middle([]) == []


def test_extract_cited_doc_ids_handles_single_adjacent_and_grouped_brackets() -> None:
    text = "Price is 29 USD [doc_1]. SLA is 4h [doc_2][doc_3] and [doc_1, doc_4]."
    assert extract_cited_doc_ids(text) == ["doc_1", "doc_2", "doc_3", "doc_4"]


def test_agent_loop_performs_followup_search_and_grounds_citations() -> None:
    retriever = _MockRetriever(
        {
            "billing limits": [RetrievedChunk("doc_plan", "Pro plan costs 29 USD.", 0.9)],
            "enterprise billing limits": [
                RetrievedChunk("doc_ent", "Enterprise daily transfer limit is 50k USD.", 0.95)
            ],
        }
    )
    model = _ScriptedModel(
        [
            AgentDraft(action="search", query="enterprise billing limits"),
            AgentDraft(
                action="answer",
                answer="Pro costs 29 USD [doc_plan] and Enterprise limit is 50k USD [doc_ent].",
            ),
        ]
    )

    res = run_rag_agent_loop("billing limits", retriever, model, top_k=2, max_steps=3)
    assert not res.abstained
    assert res.terminated_reason == "answered_grounded"
    assert res.steps_taken == 2
    assert res.citations_used == ("doc_plan", "doc_ent")
    assert retriever.queries_seen == ["billing limits", "enterprise billing limits"]
    # Second context order places doc_ent (0.95) first and doc_plan (0.9) at the end
    assert model.seen_contexts[1] == ["doc_ent", "doc_plan"]


def test_agent_loop_rejects_phantom_citation_and_recovers_on_retry() -> None:
    retriever = _MockRetriever(
        {"jwt ttl": [RetrievedChunk("doc_a", "JWT expires in 15m.", 0.9)]}
    )
    model = _ScriptedModel(
        [
            AgentDraft(action="answer", answer="JWT expires in 15m [doc_ghost]."),
            AgentDraft(action="answer", answer="JWT expires in 15m [doc_a]."),
        ]
    )

    res = run_rag_agent_loop("jwt ttl", retriever, model, max_steps=2)
    assert not res.abstained
    assert res.steps_taken == 2
    assert res.citations_used == ("doc_a",)
    assert "doc_ghost" in model.histories[1][0]


def test_agent_loop_abstains_safely_when_citations_exhaust_budget_or_no_docs() -> None:
    retriever_empty = _MockRetriever({})
    model_bad = _ScriptedModel([AgentDraft(action="answer", answer="Guess from memory [doc_1].")])
    res_empty = run_rag_agent_loop("unknown policy", retriever_empty, model_bad, max_steps=2)
    assert res_empty.abstained is True
    assert res_empty.terminated_reason == "abstained_no_evidence"
    assert res_empty.citations_used == ()

    retriever_one = _MockRetriever({"q": [RetrievedChunk("doc_1", "Some fact", 0.8)]})
    model_uncited = _ScriptedModel(
        [
            AgentDraft(action="answer", answer="No citation here."),
            AgentDraft(action="answer", answer="Still uncited."),
        ]
    )
    res_bad_cites = run_rag_agent_loop("q", retriever_one, model_uncited, max_steps=2)
    assert res_bad_cites.abstained is True
    assert res_bad_cites.terminated_reason == "invalid_citations_exhausted"


def test_agent_loop_respects_explicit_model_abstention_and_invalid_args() -> None:
    retriever = _MockRetriever({"q": [RetrievedChunk("doc_1", "Unrelated text", 0.4)]})
    model = _ScriptedModel([AgentDraft(action="abstain", reason="Context lacks answer.")])
    res = run_rag_agent_loop("q", retriever, model, max_steps=3)
    assert res.abstained is True
    assert res.terminated_reason == "abstained_model_choice"
    assert res.steps_taken == 1

    with pytest.raises(ValueError):
        run_rag_agent_loop("  ", retriever, model)
    with pytest.raises(ValueError):
        run_rag_agent_loop("q", retriever, model, max_steps=0)
    with pytest.raises(ValueError):
        run_rag_agent_loop("q", retriever, model, top_k=True)


@pytest.mark.live
def test_live_api_placeholder_skips_without_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live RAG loop check")
    assert True
