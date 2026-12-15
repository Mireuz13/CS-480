"""#124 — RAPTOR Hierarchical Tree & Collapsed Tree Retrieval."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RAPTORNode:
    """Single leaf or summary node inside a RAPTOR tree."""

    node_id: str
    level: int
    text: str
    embedding: tuple[float, ...]
    token_count: int
    children_ids: tuple[str, ...] = ()


class ClusterSummarizerProtocol(Protocol):
    """Protocol for summarizing a cluster of nodes and embedding the summary."""

    def summarize(self, texts: Sequence[str], level: int) -> str:
        """Synthesize an abstractive summary for ``texts`` at ``level``."""
        ...

    def embed(self, text: str) -> Sequence[float]:
        """Embed text into the shared dense vector space."""
        ...


@dataclass(frozen=True, slots=True)
class RAPTORTree:
    """Complete multi-level RAPTOR hierarchy."""

    nodes: tuple[RAPTORNode, ...]
    max_level: int


@dataclass(frozen=True, slots=True)
class CollapsedMatch:
    """Single node returned by Collapsed Tree search."""

    node: RAPTORNode
    similarity: float


def build_raptor_tree(
    leaf_texts: Sequence[str],
    backend: ClusterSummarizerProtocol,
    *,
    similarity_threshold: float = 0.65,
    max_cluster_size: int = 4,
    max_levels: int = 4,
    token_counter_chars_per_token: int = 4,
) -> RAPTORTree:
    """Build multi-level RAPTOR summary tree with convergence loop guards."""
    raise NotImplementedError("Implement recursive RAPTOR clustering and summarization.")


def search_collapsed_tree(
    tree: RAPTORTree,
    query_embedding: Sequence[float],
    *,
    max_tokens: int,
    top_k: int | None = None,
) -> list[CollapsedMatch]:
    """Flatten all RAPTOR levels and greedily pick highest-similarity nodes inside max_tokens."""
    raise NotImplementedError("Implement Collapsed Tree budgeted retrieval.")
