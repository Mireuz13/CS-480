"""#37: Rerank the Retrieved Chunks (ps_037_rerank_retrieved_chunks).

Semana: week_04_advanced_retrieval
Modo: implement | Stack: live | Dificultad: medium

Implementa las funciones públicas respetando firmas y type hints.
Ejecuta:
    uv run pytest week_04_advanced_retrieval/ps_037_rerank_retrieved_chunks/test_solution.py -v -m "not live"
"""
from __future__ import annotations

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
    raise NotImplementedError("TODO: Implementa rerank_chunks en starter.py")
