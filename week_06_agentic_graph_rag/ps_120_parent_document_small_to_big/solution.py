"""#120 — Parent-Document Retrieval (Small-to-Big) reference solution."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ParentDocument:
    """Complete parent document or large section returned to the LLM context."""

    parent_id: str
    text: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ChildChunk:
    """Small, high-precision indexed chunk pointing back to a ParentDocument."""

    child_id: str
    parent_id: str
    text: str
    embedding: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class ParentMatch:
    """Deduplicated parent match enriched with best matching child trace."""

    parent: ParentDocument
    score: float
    best_child_id: str
    best_child_text: str


@dataclass(frozen=True, slots=True)
class SmallToBigResult:
    """Result bundle from Small-to-Big parent-document retrieval."""

    matches: list[ParentMatch]
    orphaned_child_ids: tuple[str, ...]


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


def build_child_chunks(
    parents: Sequence[ParentDocument],
    embed_fn: Callable[[str], Sequence[float]],
    *,
    child_size_words: int = 8,
    overlap_words: int = 2,
) -> list[ChildChunk]:
    """Split each ParentDocument into small overlapping ChildChunk entries."""
    if isinstance(child_size_words, bool) or child_size_words <= 0:
        raise ValueError("child_size_words must be positive int")
    if isinstance(overlap_words, bool) or overlap_words < 0 or overlap_words >= child_size_words:
        raise ValueError("overlap_words must satisfy 0 <= overlap_words < child_size_words")

    step = child_size_words - overlap_words
    chunks: list[ChildChunk] = []
    for parent in parents:
        words = parent.text.split()
        if not words:
            continue
        if len(words) <= child_size_words:
            piece = " ".join(words)
            chunks.append(
                ChildChunk(
                    child_id=f"{parent.parent_id}::c0",
                    parent_id=parent.parent_id,
                    text=piece,
                    embedding=tuple(float(v) for v in embed_fn(piece)),
                )
            )
            continue

        start = 0
        idx = 0
        while start < len(words):
            end = start + child_size_words
            piece = " ".join(words[start:end])
            chunks.append(
                ChildChunk(
                    child_id=f"{parent.parent_id}::c{idx}",
                    parent_id=parent.parent_id,
                    text=piece,
                    embedding=tuple(float(v) for v in embed_fn(piece)),
                )
            )
            if end >= len(words):
                break
            start += step
            idx += 1
    return chunks


def retrieve_parent_documents(
    query_embedding: Sequence[float],
    children: Sequence[ChildChunk],
    parents_by_id: Mapping[str, ParentDocument],
    *,
    top_k_parents: int = 3,
    child_pool_k: int = 20,
) -> SmallToBigResult:
    """Search child embeddings, skip orphaned children safely, and dedupe by parent_id via max score."""
    if isinstance(top_k_parents, bool) or top_k_parents < 0:
        raise ValueError("top_k_parents must be non-negative int")
    if isinstance(child_pool_k, bool) or child_pool_k <= 0:
        raise ValueError("child_pool_k must be positive int")
    if not query_embedding:
        raise ValueError("query_embedding must not be empty")
    if top_k_parents == 0 or not children:
        return SmallToBigResult(matches=[], orphaned_child_ids=())

    scored_children = [
        (_cosine(query_embedding, child.embedding), child)
        for child in children
    ]
    scored_children.sort(key=lambda item: (-item[0], item[1].child_id))

    top_children = scored_children[:child_pool_k]
    best_by_parent: dict[str, ParentMatch] = {}
    orphaned: list[str] = []

    for score, child in top_children:
        parent = parents_by_id.get(child.parent_id)
        if parent is None:
            orphaned.append(child.child_id)
            continue
        prev = best_by_parent.get(child.parent_id)
        if prev is None or score > prev.score:
            best_by_parent[child.parent_id] = ParentMatch(
                parent=parent,
                score=score,
                best_child_id=child.child_id,
                best_child_text=child.text,
            )

    ranked_parents = sorted(
        best_by_parent.values(),
        key=lambda m: (-m.score, m.parent.parent_id),
    )[:top_k_parents]
    return SmallToBigResult(
        matches=ranked_parents,
        orphaned_child_ids=tuple(orphaned),
    )
