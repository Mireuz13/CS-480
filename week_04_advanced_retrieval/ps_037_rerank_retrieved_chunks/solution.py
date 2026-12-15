"""Solución de referencia para #37: Rerank the Retrieved Chunks."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Chunk candidato recuperado en primera etapa."""

    chunk_id: str
    doc_id: str
    text: str
    initial_score: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RerankedChunk:
    """Chunk reordenado tras el reranking de segunda etapa."""

    chunk_id: str
    doc_id: str
    text: str
    initial_score: float
    rerank_score: float
    final_rank: int
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class ChunkRerankerProtocol(Protocol):
    """Protocolo de reranker (mock determinista o modelo API/Cross-Encoder)."""

    def score_pairs(self, query: str, texts: Sequence[str]) -> Sequence[float]:
        """Retorna un puntaje de relevancia por cada texto en el mismo orden."""
        ...


def _validate_non_neg_int(val: int, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ValueError(f"`{name}` must be a non-negative integer, got {val!r}.")
    return val


def rerank_chunks(
    query: str,
    candidates: Sequence[RetrievedChunk],
    reranker: ChunkRerankerProtocol,
    *,
    top_k: int = 5,
    max_candidates: int = 25,
    deduplicate_by_doc: bool = False,
) -> list[RerankedChunk]:
    """Reordena hasta `max_candidates` chunks usando `reranker` y retorna los `top_k` mejores."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("`query` must be a non-empty string.")
    limit = _validate_non_neg_int(top_k, "top_k")
    budget = _validate_non_neg_int(max_candidates, "max_candidates")
    if budget == 0:
        raise ValueError("`max_candidates` must be >= 1.")

    if limit == 0 or not candidates:
        return []

    sorted_initial = sorted(
        candidates,
        key=lambda c: (-float(c.initial_score), c.chunk_id),
    )
    pool = sorted_initial[:budget]
    scores = list(reranker.score_pairs(query, [c.text for c in pool]))
    if len(scores) != len(pool):
        raise ValueError(
            f"Reranker returned {len(scores)} scores for {len(pool)} candidates."
        )

    scored_items: list[tuple[float, RetrievedChunk]] = []
    for chunk, raw_score in zip(pool, scores, strict=True):
        if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
            raise ValueError(f"Non-numeric rerank score: {raw_score!r}.")
        score = float(raw_score)
        if not math.isfinite(score):
            raise ValueError(f"Non-finite rerank score: {raw_score!r}.")
        scored_items.append((score, chunk))

    scored_items.sort(key=lambda pair: (-pair[0], -float(pair[1].initial_score), pair[1].chunk_id))

    selected: list[tuple[float, RetrievedChunk]] = []
    seen_docs: set[str] = set()
    for score, chunk in scored_items:
        if deduplicate_by_doc:
            if chunk.doc_id in seen_docs:
                continue
            seen_docs.add(chunk.doc_id)
        selected.append((score, chunk))
        if len(selected) >= limit:
            break

    return [
        RerankedChunk(
            chunk_id=chunk.chunk_id,
            doc_id=chunk.doc_id,
            text=chunk.text,
            initial_score=float(chunk.initial_score),
            rerank_score=score,
            final_rank=rank,
            metadata=dict(chunk.metadata),
        )
        for rank, (score, chunk) in enumerate(selected, start=1)
    ]
