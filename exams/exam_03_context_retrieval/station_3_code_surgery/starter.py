"""Estación 3 — Cirugía de código (exam_03_context_retrieval).

Repara `fuse_and_pack_context` para cumplir todo el contrato y pasar:
    uv run pytest exams/exam_03_context_retrieval/station_3_code_surgery/test_surgery.py -v
"""
from __future__ import annotations

import math
from collections import defaultdict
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
    """Fusiona rankings con RRF, deduplica por documento bajo presupuesto y ordena extremos.

    TODO (Cirugía de 15 min):
    Esta versión heredada aprueba casos triviales de 0–2 chunks alineados, pero falla
    silenciosamente en producción: mezcla scores crudos en lugar de usar rangos RRF,
    no deduplica `chunk_id` dentro de una lista ni `doc_id` al truncar, corta con
    `break` al encontrar un chunk grande, omite validación de parámetros y deja los
    mejores chunks en orden descendente en vez de proteger contra Lost in the Middle.
    """
    _ = rrf_k, max_chunks_per_doc
    scores: dict[str, float] = defaultdict(float)
    chunks_by_id: dict[str, RetrievedChunk] = {}

    for engine_list in ranked_lists:
        for chunk in engine_list:
            chunks_by_id[chunk.chunk_id] = chunk
            scores[chunk.chunk_id] += chunk.score

    ranked = sorted(
        chunks_by_id.values(),
        key=lambda chunk: scores[chunk.chunk_id],
        reverse=True,
    )

    packed: list[RetrievedChunk] = []
    used_tokens = 0
    for chunk in ranked:
        if used_tokens + chunk.token_count > token_budget:
            break
        packed.append(chunk)
        used_tokens += chunk.token_count

    return packed
