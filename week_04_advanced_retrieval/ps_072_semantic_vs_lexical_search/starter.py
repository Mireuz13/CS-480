"""#72: Search by Meaning, Not by Words (ps_072_semantic_vs_lexical_search).

Semana: week_04_advanced_retrieval
Modo: implement | Stack: live | Dificultad: medium

Implementa las funciones públicas respetando firmas y type hints.
Ejecuta:
    uv run pytest week_04_advanced_retrieval/ps_072_semantic_vs_lexical_search/test_solution.py -v -m "not live"
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray

SearchMode = Literal["lexical", "semantic", "hybrid"]


@dataclass(frozen=True, slots=True)
class CorpusDocument:
    """Documento del corpus técnico indexado."""

    doc_id: str
    title: str
    content: str


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Resultado rankeado devuelto por un recuperador léxico, semántico o híbrido."""

    doc_id: str
    score: float
    rank: int
    mode: SearchMode


@runtime_checkable
class EmbedderProtocol(Protocol):
    """Protocolo de embedder inyectable para pruebas offline y modelos reales."""

    def embed_documents(self, texts: Sequence[str]) -> NDArray[np.float64]:
        """Retorna matriz 2D `(N, D)` con un vector por documento."""
        ...

    def embed_query(self, query: str) -> NDArray[np.float64]:
        """Retorna vector 1D `(D,)` para la consulta."""
        ...


def lexical_search(
    query: str,
    docs: Sequence[CorpusDocument],
    *,
    top_k: int = 5,
) -> list[SearchResult]:
    """Recupera los `top_k` documentos usando BM25 léxico sobre `title + content`."""
    raise NotImplementedError("TODO: Implementa lexical_search en starter.py")


def semantic_search(
    query: str,
    docs: Sequence[CorpusDocument],
    embedder: EmbedderProtocol,
    *,
    top_k: int = 5,
) -> list[SearchResult]:
    """Recupera los `top_k` documentos usando similitud coseno en NumPy."""
    raise NotImplementedError("TODO: Implementa semantic_search en starter.py")


def hybrid_search(
    query: str,
    docs: Sequence[CorpusDocument],
    embedder: EmbedderProtocol,
    *,
    top_k: int = 5,
    rrf_k: int = 60,
) -> list[SearchResult]:
    """Combina `lexical_search` y `semantic_search` mediante Reciprocal Rank Fusion."""
    raise NotImplementedError("TODO: Implementa hybrid_search en starter.py")


def compare_lexical_vs_semantic(
    query: str,
    docs: Sequence[CorpusDocument],
    embedder: EmbedderProtocol,
    *,
    top_k: int = 3,
) -> dict[str, list[str]]:
    """Retorna los `doc_id` top-k bajo `'lexical'`, `'semantic'` y `'hybrid'`."""
    raise NotImplementedError("TODO: Implementa compare_lexical_vs_semantic en starter.py")
