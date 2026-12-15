"""#120 — Parent-Document Retrieval (Small-to-Big)."""

from __future__ import annotations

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


def build_child_chunks(
    parents: Sequence[ParentDocument],
    embed_fn: Callable[[str], Sequence[float]],
    *,
    child_size_words: int = 8,
    overlap_words: int = 2,
) -> list[ChildChunk]:
    """Split each ParentDocument into small overlapping ChildChunk entries."""
    raise NotImplementedError("Implement child chunk splitting with overlap.")


def retrieve_parent_documents(
    query_embedding: Sequence[float],
    children: Sequence[ChildChunk],
    parents_by_id: Mapping[str, ParentDocument],
    *,
    top_k_parents: int = 3,
    child_pool_k: int = 20,
) -> SmallToBigResult:
    """Search child embeddings, skip orphaned children safely, and dedupe by parent_id via max score."""
    raise NotImplementedError("Implement Small-to-Big parent deduplication and retrieval.")
