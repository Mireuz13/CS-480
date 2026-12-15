"""Solución de referencia para Estación 3 — Cirugía de Código (exam_03_context_retrieval)."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Fragmento recuperado por un motor de búsqueda con su costo en tokens."""

    chunk_id: str
    doc_id: str
    text: str
    score: float
    token_count: int

    def __post_init__(self) -> None:
        if not self.chunk_id or not self.doc_id:
            raise ValueError("chunk_id and doc_id must be non-empty strings.")
        if not math.isfinite(self.score):
            raise ValueError(f"score must be finite, got {self.score!r}.")
        if self.token_count <= 0:
            raise ValueError(f"token_count must be positive, got {self.token_count}.")


def fuse_and_pack_context(
    ranked_lists: Iterable[Iterable[RetrievedChunk]],
    token_budget: int,
    *,
    rrf_k: int = 60,
    max_chunks_per_doc: int = 1,
) -> list[RetrievedChunk]:
    """Fusiona rankings con RRF, deduplica por documento bajo presupuesto y ordena extremos."""
    if token_budget < 0:
        raise ValueError(f"token_budget must be >= 0, got {token_budget}.")
    if rrf_k <= 0:
        raise ValueError(f"rrf_k must be positive, got {rrf_k}.")
    if max_chunks_per_doc <= 0:
        raise ValueError(f"max_chunks_per_doc must be positive, got {max_chunks_per_doc}.")

    rrf_scores: dict[str, float] = defaultdict(float)
    chunks_by_id: dict[str, RetrievedChunk] = {}

    for engine_list in ranked_lists:
        seen_in_list: set[str] = set()
        for rank, chunk in enumerate(engine_list, start=1):
            if chunk.chunk_id in seen_in_list:
                continue
            seen_in_list.add(chunk.chunk_id)
            chunks_by_id.setdefault(chunk.chunk_id, chunk)
            rrf_scores[chunk.chunk_id] += 1.0 / (rrf_k + rank)

    if token_budget == 0 or not chunks_by_id:
        return []

    ranked = sorted(
        chunks_by_id.values(),
        key=lambda chunk: (-rrf_scores[chunk.chunk_id], chunk.doc_id, chunk.chunk_id),
    )

    selected: list[RetrievedChunk] = []
    doc_counts: Counter[str] = Counter()
    used_tokens = 0
    for chunk in ranked:
        if doc_counts[chunk.doc_id] >= max_chunks_per_doc:
            continue
        if used_tokens + chunk.token_count > token_budget:
            continue
        selected.append(chunk)
        used_tokens += chunk.token_count
        doc_counts[chunk.doc_id] += 1

    # Patrón anti-"Lost in the Middle" (Paper 01): mejores en extremos [1, 3, ..., 4, 2].
    return selected[0::2] + selected[1::2][::-1]
