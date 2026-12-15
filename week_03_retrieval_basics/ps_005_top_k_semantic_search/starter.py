"""#05: Build Top-K Semantic Search (ps_005_top_k_semantic_search).

Semana: week_03_retrieval_basics
Modo: implement | Stack: numpy | Dificultad: easy

Implementa las funciones y clases públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_03_retrieval_basics/ps_005_top_k_semantic_search/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy.typing as npt


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Resultado rankeado de búsqueda semántica."""

    doc_id: str
    score: float
    rank: int


def top_k_search(
    query_vec: npt.ArrayLike,
    doc_vectors: npt.ArrayLike,
    doc_ids: Sequence[str],
    k: int = 5,
    min_score: float | None = None,
) -> list[SearchResult]:
    """Busca los `k` documentos con mayor similitud coseno respecto a `query_vec`.

    Reglas:
    - Cálculo de similitud vectorizado con NumPy; vectores de norma 0 producen `0.0` (sin `NaN`).
    - Filtra resultados con `score < min_score` cuando `min_score` no es `None`.
    - Orden descendente por `score` con desempate determinista por `doc_id` ascendente.
    - Asigna `rank` 1-based (`1, 2, ...`).
    - Si `k <= 0` o el corpus está vacío, retorna `[]` (después de validar los argumentos).
    - Si `k > len(doc_ids)`, retorna todos los documentos que cumplan `min_score`.

    Ejemplo:
        >>> top_k_search([1.0, 0.0], [[0.0, 1.0], [2.0, 0.0]], ["d2", "d1"], k=1)
        [SearchResult(doc_id='d1', score=1.0, rank=1)]

    Raises:
        ValueError: Si las formas o dimensiones son incompatibles, hay valores no finitos,
            `len(doc_ids) != doc_vectors.shape[0]`, o existen `doc_ids` duplicados.
    """
    raise NotImplementedError("TODO: Implementa top_k_search en starter.py")


class SemanticIndex:
    """Índice vectorial en memoria con normalización L2 y soporte para hot-swap."""

    def __init__(self, dimension: int | None = None) -> None:
        """Inicializa el índice, validando `dimension > 0` si se especifica."""
        raise NotImplementedError("TODO: Implementa SemanticIndex.__init__ en starter.py")

    def __len__(self) -> int:
        """Retorna el número de documentos indexados."""
        raise NotImplementedError("TODO: Implementa SemanticIndex.__len__ en starter.py")

    @property
    def dimension(self) -> int | None:
        """Dimensión esperada de los embeddings en el índice, o `None` si aún no se infiere."""
        raise NotImplementedError("TODO: Implementa SemanticIndex.dimension en starter.py")

    def add(self, doc_ids: Sequence[str], vectors: npt.ArrayLike) -> None:
        """Agrega un lote de documentos y vectores `(M, D)` al índice."""
        raise NotImplementedError("TODO: Implementa SemanticIndex.add en starter.py")

    def clear(self) -> None:
        """Vacía todos los documentos almacenados (útil para hot-swap de índice)."""
        raise NotImplementedError("TODO: Implementa SemanticIndex.clear en starter.py")

    def search(
        self,
        query_vec: npt.ArrayLike,
        k: int = 5,
        min_score: float | None = None,
    ) -> list[SearchResult]:
        """Recupera los `top-k` resultados usando MIPS sobre vectores unitarios."""
        raise NotImplementedError("TODO: Implementa SemanticIndex.search en starter.py")
