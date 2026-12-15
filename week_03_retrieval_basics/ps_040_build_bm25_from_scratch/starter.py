"""#40: Build BM25 From Scratch (ps_040_build_bm25_from_scratch).

Semana: week_03_retrieval_basics
Modo: implement | Stack: stdlib | Dificultad: medium

Implementa las funciones y clases públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_03_retrieval_basics/ps_040_build_bm25_from_scratch/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BM25Result:
    """Resultado individual rankeado por BM25."""

    doc_id: str
    score: float
    rank: int


def tokenize(text: str) -> list[str]:
    """Normaliza `text` a minúsculas y extrae tokens léxicos (`\\w+`).

    Ejemplo:
        >>> tokenize("Error ERR_AUTH_409 en Pod-v2!")
        ['error', 'err_auth_409', 'en', 'pod', 'v2']

    Raises:
        TypeError: Si `text` no es `str`.
    """
    raise NotImplementedError("TODO: Implementa tokenize en starter.py")


class BM25Index:
    """Índice léxico Okapi BM25 implementado desde cero en Python puro."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        """Inicializa hiperparámetros BM25 validando `k1 >= 0` y `0 <= b <= 1`."""
        raise NotImplementedError("TODO: Implementa BM25Index.__init__ en starter.py")

    def __len__(self) -> int:
        """Retorna la cantidad de documentos indexados."""
        raise NotImplementedError("TODO: Implementa BM25Index.__len__ en starter.py")

    @property
    def avgdl(self) -> float:
        """Longitud promedio (en tokens) de los documentos del corpus."""
        raise NotImplementedError("TODO: Implementa BM25Index.avgdl en starter.py")

    def fit(
        self,
        documents: Sequence[tuple[str, str]] | Mapping[str, str],
    ) -> BM25Index:
        """Indexa el corpus `(doc_id, text)` calculando `df`, `dl`, `avgdl` e IDF estabilizado."""
        raise NotImplementedError("TODO: Implementa BM25Index.fit en starter.py")

    def idf(self, term: str) -> float:
        """Retorna `math.log(1.0 + (N - df + 0.5) / (df + 0.5))` o `0.0` si es OOV/vacío."""
        raise NotImplementedError("TODO: Implementa BM25Index.idf en starter.py")

    def score(self, doc_id: str, query: str) -> float:
        """Calcula el puntaje BM25 exacto de `doc_id` respecto a `query`."""
        raise NotImplementedError("TODO: Implementa BM25Index.score en starter.py")

    def search(
        self,
        query: str,
        k: int = 5,
        *,
        include_zero_scores: bool = False,
    ) -> list[BM25Result]:
        """Retorna el Top-K ordenado por `(-score, doc_id)`."""
        raise NotImplementedError("TODO: Implementa BM25Index.search en starter.py")
