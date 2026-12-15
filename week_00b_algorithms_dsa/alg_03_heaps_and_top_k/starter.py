"""alg_03: Colas de Prioridad y Top-K en Streams (alg_03_heaps_and_top_k).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `StreamingTopK` y `top_k_documents` usando `heapq` con un min-heap
acotado de tamaño <= k en O(N log K) y desempate determinista por `doc_id` ascendente.

Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_03_heaps_and_top_k/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Iterable


class StreamingTopK:
    """Mantiene incrementalmente los K documentos con mayor score en O(log K) por evento."""

    def __init__(self, k: int) -> None:
        """Inicializa la estructura para retener hasta `k >= 0` documentos.

        Raises:
            ValueError: Si `k < 0` o es un booleano.
        """
        raise NotImplementedError("TODO: Implementa StreamingTopK.__init__ en starter.py")

    @property
    def k(self) -> int:
        """Cantidad máxima de elementos retenidos."""
        raise NotImplementedError("TODO: Implementa StreamingTopK.k en starter.py")

    def __len__(self) -> int:
        """Cantidad de elementos actualmente almacenados en el heap (<= k)."""
        raise NotImplementedError("TODO: Implementa StreamingTopK.__len__ en starter.py")

    def push(self, doc_id: str, score: float) -> None:
        """Procesa un par `(doc_id, score)` en O(log K) actualizando el Top-K.

        Regla de prioridad:
        - Mayor `score` es mejor.
        - Ante empate exacto de `score`, menor `doc_id` lexicográfico es mejor
          (por lo tanto, en la raíz del min-heap vive el `doc_id` MAYOR para ser desalojado primero).

        Raises:
            ValueError: Si `doc_id` está vacío, `score` es booleano o `math.isnan(score)`.
        """
        raise NotImplementedError("TODO: Implementa StreamingTopK.push en starter.py")

    def top(self) -> list[tuple[str, float]]:
        """Retorna los Top-K actuales ordenados por `score` descendente y `doc_id` ascendente.

        No debe vaciar ni corromper el heap interno.
        """
        raise NotImplementedError("TODO: Implementa StreamingTopK.top en starter.py")


def top_k_documents(
    stream: Iterable[tuple[str, float]],
    k: int,
) -> list[tuple[str, float]]:
    """Retorna los `k` documentos con mayor score de `stream` en O(N log K) y espacio O(K).

    Args:
        stream: Iterable (posiblemente generador de una sola pasada) de pares `(doc_id, score)`.
        k: Número máximo de documentos a retornar (`>= 0`).

    Returns:
        Lista de hasta `k` tuplas `(doc_id, score)` ordenadas por `score` descendente
        y `doc_id` ascendente en caso de empate.
    """
    raise NotImplementedError("TODO: Implementa top_k_documents en starter.py")
