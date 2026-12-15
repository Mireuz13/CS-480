"""Suite determinista pytest para #37: Rerank the Retrieved Chunks."""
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
RetrievedChunk = mod.RetrievedChunk
RerankedChunk = mod.RerankedChunk
rerank_chunks = mod.rerank_chunks


class _KeywordReranker:
    def __init__(self, target_phrase: str) -> None:
        self.target = target_phrase
        self.called_with: list[list[str]] = []

    def score_pairs(self, query: str, texts: Sequence[str]) -> Sequence[float]:
        self.called_with.append(list(texts))
        return [
            (0.95 if self.target in t else 0.15)
            for t in texts
        ]


def test_rerank_promotes_deep_relevant_candidate_and_preserves_metadata() -> None:
    candidates = [
        RetrievedChunk("c1", "d1", "texto generico 1", 0.90, {"page": 1}),
        RetrievedChunk("c2", "d1", "texto generico 2", 0.85, {"page": 2}),
        RetrievedChunk("c3", "d2", "evidencia exacta: timeout de 30s", 0.40, {"page": 7}),
    ]
    reranker = _KeywordReranker("timeout de 30s")
    out = rerank_chunks("¿cuál es el timeout?", candidates, reranker, top_k=2)

    assert len(out) == 2
    assert isinstance(out[0], RerankedChunk)
    assert out[0].chunk_id == "c3"
    assert out[0].final_rank == 1
    assert out[0].rerank_score == pytest.approx(0.95)
    assert out[0].metadata == {"page": 7}
    # Defensive metadata copy
    out[0].metadata["page"] = 999
    assert candidates[2].metadata == {"page": 7}


def test_rerank_respects_max_candidates_budget() -> None:
    candidates = [
        RetrievedChunk(f"c{i}", f"d{i}", f"chunk {i}", initial_score=1.0 - i * 0.05)
        for i in range(10)
    ]
    reranker = _KeywordReranker("chunk 8")
    out = rerank_chunks("buscar", candidates, reranker, top_k=3, max_candidates=4)
    assert len(reranker.called_with[0]) == 4
    assert len(out) == 3
    assert all(r.chunk_id != "c8" for r in out)


def test_deduplicate_by_doc_keeps_highest_reranked_chunk_per_doc() -> None:
    candidates = [
        RetrievedChunk("d1#c0", "d1", "evidencia exacta A", 0.9),
        RetrievedChunk("d1#c1", "d1", "evidencia exacta B", 0.8),
        RetrievedChunk("d2#c0", "d2", "evidencia secundaria", 0.7),
    ]
    reranker = _KeywordReranker("evidencia")
    out = rerank_chunks("q", candidates, reranker, top_k=2, deduplicate_by_doc=True)
    assert [r.doc_id for r in out] == ["d1", "d2"]
    assert out[0].chunk_id == "d1#c0"


def test_empty_candidates_or_zero_top_k_skips_reranker_call() -> None:
    reranker = _KeywordReranker("x")
    assert rerank_chunks("q", [], reranker, top_k=3) == []
    assert rerank_chunks("q", [RetrievedChunk("c1", "d1", "t", 0.5)], reranker, top_k=0) == []
    assert reranker.called_with == []


def test_tie_break_uses_initial_score_then_chunk_id() -> None:
    candidates = [
        RetrievedChunk("c_b", "d1", "mismo", 0.6),
        RetrievedChunk("c_a", "d2", "mismo", 0.6),
        RetrievedChunk("c_hi", "d3", "mismo", 0.9),
    ]
    reranker = _KeywordReranker("mismo")
    out = rerank_chunks("q", candidates, reranker, top_k=3)
    assert [r.chunk_id for r in out] == ["c_hi", "c_a", "c_b"]


def test_malformed_reranker_outputs_raise_value_error() -> None:
    class _BadLength:
        def score_pairs(self, query: str, texts: Sequence[str]) -> Sequence[float]:
            return [0.5]

    class _NaNReranker:
        def score_pairs(self, query: str, texts: Sequence[str]) -> Sequence[float]:
            return [float("nan")] * len(texts)

    cands = [RetrievedChunk("c1", "d1", "a", 0.5), RetrievedChunk("c2", "d2", "b", 0.4)]
    with pytest.raises(ValueError):
        rerank_chunks("q", cands, _BadLength())
    with pytest.raises(ValueError):
        rerank_chunks("q", cands, _NaNReranker())


@pytest.mark.parametrize("bad_query", ["", "   "])
def test_invalid_arguments_raise_value_error(bad_query: str) -> None:
    reranker = _KeywordReranker("x")
    with pytest.raises(ValueError):
        rerank_chunks(bad_query, [], reranker)
    with pytest.raises(ValueError):
        rerank_chunks("q", [], reranker, top_k=-1)
    with pytest.raises(ValueError):
        rerank_chunks("q", [], reranker, max_candidates=0)


@pytest.mark.live
def test_live_rerank_with_cohere_or_llm() -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("Set OPENAI_API_KEY to run live rerank test.")
    pytest.skip("Live rerank test requires external API call.")
