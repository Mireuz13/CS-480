"""#124 — RAPTOR Hierarchical Tree & Collapsed Tree Retrieval solution."""

from __future__ import annotations

import math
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


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError(f"Embedding dimension mismatch: {len(a)} != {len(b)}")
    if not a:
        raise ValueError("Embedding vectors must not be empty")
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b, strict=True):
        fx, fy = float(x), float(y)
        dot += fx * fy
        na += fx * fx
        nb += fy * fy
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (math.sqrt(na) * math.sqrt(nb))))


def _estimate_tokens(text: str, chars_per_tok: int) -> int:
    return max(1, math.ceil(len(text.strip()) / chars_per_tok))


def _greedy_cluster(
    nodes: Sequence[RAPTORNode],
    similarity_threshold: float,
    max_cluster_size: int,
) -> list[list[RAPTORNode]]:
    clusters: list[list[RAPTORNode]] = []
    centroids: list[tuple[float, ...]] = []

    for node in nodes:
        best_idx = -1
        best_sim = -math.inf
        for idx, cent in enumerate(centroids):
            if len(clusters[idx]) >= max_cluster_size:
                continue
            sim = _cosine(node.embedding, cent)
            if sim >= similarity_threshold and sim > best_sim:
                best_sim = sim
                best_idx = idx
        if best_idx == -1:
            clusters.append([node])
            centroids.append(node.embedding)
        else:
            clusters[best_idx].append(node)
            # Recompute cluster mean centroid
            grp = clusters[best_idx]
            dim = len(node.embedding)
            centroids[best_idx] = tuple(
                sum(n.embedding[d] for n in grp) / len(grp) for d in range(dim)
            )
    return clusters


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
    if not leaf_texts:
        raise ValueError("leaf_texts must not be empty")
    if isinstance(max_cluster_size, bool) or max_cluster_size < 2:
        raise ValueError("max_cluster_size must be >= 2")
    if isinstance(max_levels, bool) or max_levels <= 0:
        raise ValueError("max_levels must be positive int")
    if isinstance(similarity_threshold, bool) or not (-1.0 <= similarity_threshold <= 1.0):
        raise ValueError("similarity_threshold must be in [-1.0, 1.0]")

    all_nodes: list[RAPTORNode] = []
    current_level_nodes: list[RAPTORNode] = []

    for idx, raw in enumerate(leaf_texts):
        txt = raw.strip()
        if not txt:
            continue
        emb = tuple(float(v) for v in backend.embed(txt))
        node = RAPTORNode(
            node_id=f"L0_n{idx}",
            level=0,
            text=txt,
            embedding=emb,
            token_count=_estimate_tokens(txt, token_counter_chars_per_token),
            children_ids=(),
        )
        all_nodes.append(node)
        current_level_nodes.append(node)

    if not all_nodes:
        raise ValueError("leaf_texts yielded zero non-empty leaves")

    top_level = 0
    for level in range(1, max_levels + 1):
        if len(current_level_nodes) <= 1:
            break
        clusters = _greedy_cluster(
            current_level_nodes, similarity_threshold, max_cluster_size
        )
        # Stop cleanly if clustering made zero reduction (all singletons).
        if len(clusters) >= len(current_level_nodes):
            break

        next_nodes: list[RAPTORNode] = []
        for c_idx, grp in enumerate(clusters):
            if len(grp) == 1:
                # Singleton stays at its existing level; avoid redundant trivial summary copies
                continue
            summary_txt = backend.summarize([n.text for n in grp], level).strip()
            if not summary_txt:
                continue
            summary_emb = tuple(float(v) for v in backend.embed(summary_txt))
            s_node = RAPTORNode(
                node_id=f"L{level}_n{c_idx}",
                level=level,
                text=summary_txt,
                embedding=summary_emb,
                token_count=_estimate_tokens(summary_txt, token_counter_chars_per_token),
                children_ids=tuple(n.node_id for n in grp),
            )
            all_nodes.append(s_node)
            next_nodes.append(s_node)

        if not next_nodes:
            break
        top_level = level
        current_level_nodes = next_nodes

    return RAPTORTree(nodes=tuple(all_nodes), max_level=top_level)


def search_collapsed_tree(
    tree: RAPTORTree,
    query_embedding: Sequence[float],
    *,
    max_tokens: int,
    top_k: int | None = None,
) -> list[CollapsedMatch]:
    """Flatten all RAPTOR levels and greedily pick highest-similarity nodes inside max_tokens."""
    if isinstance(max_tokens, bool) or max_tokens <= 0:
        raise ValueError("max_tokens must be positive int")
    if top_k is not None and (isinstance(top_k, bool) or top_k < 0):
        raise ValueError("top_k must be non-negative int")
    if not tree.nodes or top_k == 0:
        return []

    scored = [
        CollapsedMatch(node=n, similarity=_cosine(query_embedding, n.embedding))
        for n in tree.nodes
    ]
    scored.sort(key=lambda m: (-m.similarity, -m.node.level, m.node.node_id))

    selected: list[CollapsedMatch] = []
    tokens_used = 0
    for match in scored:
        if top_k is not None and len(selected) >= top_k:
            break
        if tokens_used + match.node.token_count > max_tokens:
            continue
        selected.append(match)
        tokens_used += match.node.token_count

    return selected
