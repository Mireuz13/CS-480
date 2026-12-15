"""Tests for #118 — Multi-Query RAG-Fusion."""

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
    module_name = f"ps_118_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RankedCandidate = mod.RankedCandidate
build_query_variants = mod.build_query_variants
fuse_rankings_rrf = mod.fuse_rankings_rrf
rag_fusion_search = mod.rag_fusion_search


class _MockExpander:
    def __init__(self, outputs: list[str]) -> None:
        self._outputs = outputs

    def expand(self, query: str, num_rewrites: int) -> Sequence[str]:
        return self._outputs[:num_rewrites] if num_rewrites < len(self._outputs) else self._outputs


class _MockRetriever:
    def __init__(self, table: dict[str, list[RankedCandidate]]) -> None:
        self._table = table
        self.queries_called: list[str] = []

    def retrieve(self, query: str, top_k: int) -> Sequence[RankedCandidate]:
        self.queries_called.append(query)
        return self._table.get(query, [])[:top_k]


def test_build_query_variants_preserves_original_first_and_dedupes() -> None:
    variants = build_query_variants(
        "Billing outage in Jan",
        ["  ", "BILLING  outage in jan", "billing invoice rejection", "v3.2 API timeout", "extra ignored"],
        max_queries=3,
    )
    assert variants == [
        "Billing outage in Jan",
        "billing invoice rejection",
        "v3.2 API timeout",
    ]


def test_rrf_fusion_promotes_multi_angle_consensus_and_prevents_double_count() -> None:
    ranked_lists = [
        ("q0", [RankedCandidate("d_billing", "Billing"), RankedCandidate("d_misc", "Misc")]),
        ("q1", [RankedCandidate("d_v32", "v3.2"), RankedCandidate("d_billing", "Billing"), RankedCandidate("d_billing", "Dup!")]),
        ("q2", [RankedCandidate("d_billing", "Billing"), RankedCandidate("d_v32", "v3.2")]),
    ]
    fused = fuse_rankings_rrf(ranked_lists, rrf_k=60, top_k=3)
    assert [d.doc_id for d in fused] == ["d_billing", "d_v32", "d_misc"]
    # d_billing = 1/61 + 1/62 + 1/61 (dup ignored)
    assert math.isclose(fused[0].rrf_score, 1 / 61 + 1 / 62 + 1 / 61, rel_tol=1e-9)
    assert math.isclose(fused[1].rrf_score, 1 / 61 + 1 / 62, rel_tol=1e-9)


def test_rag_fusion_end_to_end_bridges_paraphrases() -> None:
    expander = _MockExpander(["OOMKilled exit 137", "kubernetes memory cgroup limit"])
    retriever = _MockRetriever(
        {
            "container dies 137": [RankedCandidate("doc_noise", "Noise"), RankedCandidate("doc_oom", "OOM")],
            "OOMKilled exit 137": [RankedCandidate("doc_oom", "OOM"), RankedCandidate("doc_k8s", "K8s")],
            "kubernetes memory cgroup limit": [RankedCandidate("doc_oom", "OOM"), RankedCandidate("doc_mem", "Mem")],
        }
    )
    res = rag_fusion_search("container dies 137", expander, retriever, max_queries=3, final_top_k=2)
    assert res.queries_used[0] == "container dies 137"
    assert res.hits[0].doc_id == "doc_oom"
    assert len(res.hits[0].matched_queries) == 3


def test_edge_cases_and_validation() -> None:
    expander = _MockExpander([])
    retriever = _MockRetriever({})
    zero_res = rag_fusion_search("ping", expander, retriever, final_top_k=0)
    assert zero_res.hits == []
    assert retriever.queries_called == []

    with pytest.raises(ValueError):
        rag_fusion_search("   ", expander, retriever)
    with pytest.raises(ValueError):
        fuse_rankings_rrf([], rrf_k=0)
    with pytest.raises(ValueError):
        build_query_variants("ok", [], max_queries=True)
