"""Solución de referencia para alg_03: Colas de Prioridad y Top-K en Streams."""
from __future__ import annotations

import heapq
import math
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class _HeapEntry:
    """Wrapper para min-heap donde el elemento menor es el PEOR candidato del Top-K."""

    score: float
    doc_id: str

    def __lt__(self, other: _HeapEntry) -> bool:
        if self.score != other.score:
            return self.score < other.score
        # Ante empate de score, doc_id mayor lexicográficamente es peor (se desaloja antes).
        return self.doc_id > other.doc_id


class StreamingTopK:
    """Mantiene incrementalmente los K documentos con mayor score en O(log K) por evento."""

    def __init__(self, k: int) -> None:
        if isinstance(k, bool) or k < 0:
            raise ValueError("k must be a non-negative integer.")
        self._k: int = k
        self._heap: list[_HeapEntry] = []

    @property
    def k(self) -> int:
        """Cantidad máxima de elementos retenidos."""
        return self._k

    def __len__(self) -> int:
        return len(self._heap)

    def push(self, doc_id: str, score: float) -> None:
        if not doc_id:
            raise ValueError("doc_id must be a non-empty string.")
        if isinstance(score, bool):
            raise ValueError("score must be a numeric float/int, not bool.")
        numeric_score = float(score)
        if math.isnan(numeric_score):
            raise ValueError("score must not be NaN.")

        if self._k == 0:
            return

        entry = _HeapEntry(score=numeric_score, doc_id=doc_id)
        if len(self._heap) < self._k:
            heapq.heappush(self._heap, entry)
        elif self._heap[0] < entry:
            heapq.heapreplace(self._heap, entry)

    def top(self) -> list[tuple[str, float]]:
        ordered = sorted(self._heap, key=lambda item: (-item.score, item.doc_id))
        return [(item.doc_id, item.score) for item in ordered]


def top_k_documents(
    stream: Iterable[tuple[str, float]],
    k: int,
) -> list[tuple[str, float]]:
    """Retorna los `k` documentos con mayor score de `stream` en O(N log K) y espacio O(K)."""
    tracker = StreamingTopK(k)
    for doc_id, score in stream:
        tracker.push(doc_id, score)
    return tracker.top()
