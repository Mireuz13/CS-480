"""Tests for #125 — GraphRAG Entity Merge & Global Map-Reduce."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_125_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RawEntityMention = mod.RawEntityMention
RawEdgeMention = mod.RawEdgeMention
PartialMapAnswer = mod.PartialMapAnswer
merge_knowledge_graph = mod.merge_knowledge_graph
detect_communities = mod.detect_communities
answer_global_question = mod.answer_global_question


class _MockGraphBackend:
    def __init__(self, map_scores: dict[str, float]) -> None:
        self._scores = map_scores
        self.reduced_ids: list[str] = []

    def summarize_community(self, community: mod.Community, nodes: Mapping[str, mod.CanonicalNode]) -> str:
        names = ", ".join(nodes[nid].display_name for nid in community.node_ids)
        return f"Community {community.community_id}: {names}"

    def map_answer(self, question: str, community_id: str, community_report: str) -> PartialMapAnswer:
        score = self._scores.get(community_id, 0.0)
        return PartialMapAnswer(community_id, f"Insight from {community_id}", score)

    def reduce_answers(self, question: str, ranked_partials: Sequence[PartialMapAnswer]) -> str:
        self.reduced_ids = [p.community_id for p in ranked_partials]
        return " | ".join(f"{p.key_points} [{p.community_id}]" for p in ranked_partials)


def test_merge_canonicalizes_aliases_sums_duplicate_edges_and_drops_self_loops() -> None:
    aliases = {"k8s": "kubernetes", "authsvc": "auth service"}
    entities = [
        RawEntityMention("Kubernetes", "infra", "Orchestrator"),
        RawEntityMention("K8s", "infra", "Cluster manager"),
        RawEntityMention("AuthSvc", "service", "Token issuer"),
        RawEntityMention("Auth Service", "service", "Token issuer"),  # duplicate desc
    ]
    edges = [
        RawEdgeMention("AuthSvc", "runs on", "K8s", weight=1.5, description="Deployment"),
        RawEdgeMention("Auth Service", "RUNS_ON", "Kubernetes", weight=2.5, description="Helm chart"),
        RawEdgeMention("K8s", "calls", "Kubernetes", weight=1.0, description="self-loop"),
    ]
    graph = merge_knowledge_graph(entities, edges, aliases=aliases, keep_self_loops=False)
    assert set(graph.nodes.keys()) == {"auth_service", "kubernetes"}
    assert graph.nodes["kubernetes"].mention_count == 2
    assert graph.nodes["auth_service"].descriptions == ("Token issuer",)
    assert len(graph.edges) == 1
    assert graph.edges[0].total_weight == 4.0


def test_detect_communities_and_map_reduce_filters_zero_helpfulness() -> None:
    graph = merge_knowledge_graph(
        entities=[],
        edges=[
            RawEdgeMention("Billing", "depends_on", "Postgres"),
            RawEdgeMention("Postgres", "replicates_to", "Replica"),
            RawEdgeMention("Frontend", "calls", "CDN"),
        ],
    )
    comms = detect_communities(graph)
    assert len(comms) == 2
    assert len(comms[0].node_ids) == 3  # billing cluster largest -> comm_0

    backend = _MockGraphBackend({"comm_0": 9.0, "comm_1": 0.0})
    res = answer_global_question("What are systemic DB risks?", graph, backend, min_helpfulness=1.0)
    assert res.communities_scanned == 2
    assert [p.community_id for p in res.helpful_partials] == ["comm_0"]
    assert backend.reduced_ids == ["comm_0"]
    assert "[comm_0]" in res.final_answer


def test_empty_helpful_partials_and_validation() -> None:
    graph = merge_knowledge_graph([], [RawEdgeMention("A", "links", "B")])
    backend = _MockGraphBackend({"comm_0": 0.0})
    res = answer_global_question("unrelated?", graph, backend)
    assert res.helpful_partials == ()

    with pytest.raises(ValueError):
        answer_global_question("  ", graph, backend)
    with pytest.raises(ValueError):
        merge_knowledge_graph([], [RawEdgeMention("A", "r", "B", weight=-1.0)])
