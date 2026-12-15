"""Tests for #124 — RAPTOR Hierarchical Tree & Collapsed Tree Retrieval."""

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
    module_name = f"ps_124_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RAPTORNode = mod.RAPTORNode
RAPTORTree = mod.RAPTORTree
build_raptor_tree = mod.build_raptor_tree
search_collapsed_tree = mod.search_collapsed_tree


class _MockSummarizerEmbedder:
    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self._vecs = vectors

    def summarize(self, texts: Sequence[str], level: int) -> str:
        joined = " | ".join(t[:12] for t in texts)
        return f"Summary_L{level}: {joined}"

    def embed(self, text: str) -> Sequence[float]:
        for key, vec in self._vecs.items():
            if key in text:
                return vec
        return [0.5, 0.5]


def test_build_raptor_tree_creates_multi_level_summaries_and_stops_cleanly() -> None:
    backend = _MockSummarizerEmbedder(
        {
            "Billing 1": [1.0, 0.0],
            "Billing 2": [0.98, 0.2],
            "Auth 1": [0.0, 1.0],
            "Auth 2": [0.15, 0.99],
            "Summary_L1": [0.7, 0.7],
            "Summary_L2": [0.7, 0.7],
        }
    )
    tree = build_raptor_tree(
        ["Billing 1 spec", "Billing 2 tax", "Auth 1 jwt", "Auth 2 oauth"],
        backend,
        similarity_threshold=0.80,
        max_cluster_size=2,
        max_levels=3,
    )
    levels = {n.level for n in tree.nodes}
    assert 0 in levels
    assert 1 in levels
    assert tree.max_level >= 1


def test_collapsed_tree_respects_token_budget_and_mixes_levels() -> None:
    """Slide 5 sanity check: 150-token budget selects summary_A(60) + leaf_3(50) + leaf_1(40), skipping summary_B(55)."""
    nodes = (
        RAPTORNode("node_L1_summary_A", 1, "Summary A", (0.92, math.sqrt(1 - 0.92**2)), 60),
        RAPTORNode("node_L0_leaf_3", 0, "Leaf 3", (0.87, math.sqrt(1 - 0.87**2)), 50),
        RAPTORNode("node_L1_summary_B", 1, "Summary B", (0.84, math.sqrt(1 - 0.84**2)), 55),
        RAPTORNode("node_L0_leaf_1", 0, "Leaf 1", (0.75, math.sqrt(1 - 0.75**2)), 40),
    )
    tree = RAPTORTree(nodes=nodes, max_level=1)
    matches = search_collapsed_tree(tree, (1.0, 0.0), max_tokens=150)
    picked_ids = [m.node.node_id for m in matches]
    assert picked_ids == ["node_L1_summary_A", "node_L0_leaf_3", "node_L0_leaf_1"]
    assert sum(m.node.token_count for m in matches) == 150
    assert {m.node.level for m in matches} == {0, 1}


def test_singleton_clusters_stop_recursion_without_infinite_loop() -> None:
    backend = _MockSummarizerEmbedder(
        {"Doc A": [1.0, 0.0], "Doc B": [0.0, 1.0], "Doc C": [-1.0, 0.0]}
    )
    tree = build_raptor_tree(
        ["Doc A", "Doc B", "Doc C"], backend, similarity_threshold=0.95, max_levels=5
    )
    assert tree.max_level == 0
    assert len(tree.nodes) == 3


def test_invalid_inputs_raise_value_error() -> None:
    backend = _MockSummarizerEmbedder({})
    with pytest.raises(ValueError):
        build_raptor_tree([], backend)
    with pytest.raises(ValueError):
        build_raptor_tree(["   "], backend)
    with pytest.raises(ValueError):
        search_collapsed_tree(RAPTORTree((), 0), (1.0, 0.0), max_tokens=0)
