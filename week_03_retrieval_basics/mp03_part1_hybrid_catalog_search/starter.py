"""MP3 Parte 1 (Proyecto 03): Search the Problem Catalog (`mp03_part1_hybrid_catalog_search`).

Semana: week_03_retrieval_basics | Alcance: 22 pasos · ~2h
Implementa las funciones y clases por etapas respetando los tipos e invariantes
especificados en `README.md`.

Ejecuta:
    uv run pytest week_03_retrieval_basics/mp03_part1_hybrid_catalog_search/ -v -m "not live"
"""
from __future__ import annotations

import math
import threading
from collections.abc import Callable, Iterable, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np
from numpy.typing import NDArray

RetrieverMode = Literal["bm25", "dense", "hybrid"]
VALID_RETRIEVERS: frozenset[str] = frozenset({"bm25", "dense", "hybrid"})


def _require_non_neg_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"`{name}` must be a non-negative integer, got {value!r}.")
    return value


def _require_positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"`{name}` must be an integer > 0, got {value!r}.")
    return value


def _require_non_neg_float(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"`{name}` must be a finite non-negative number, got {value!r}.")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        raise ValueError(f"`{name}` must be a finite non-negative number, got {value!r}.")
    return numeric


def _require_unit_float(value: float, name: str) -> float:
    numeric = _require_non_neg_float(value, name)
    if numeric > 1.0:
        raise ValueError(f"`{name}` must be between 0.0 and 1.0, got {value!r}.")
    return numeric


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    """Documento crudo del catálogo de problemas o base de conocimiento."""

    doc_id: str
    title: str
    content: str
    tags: tuple[str, ...] = ()
    source: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.doc_id, str) or not self.doc_id.strip():
            raise ValueError("`doc_id` must be a non-empty string.")
        if not isinstance(self.title, str):
            raise ValueError("`title` must be a string.")
        if not isinstance(self.content, str):
            raise ValueError("`content` must be a string.")
        if not isinstance(self.tags, tuple) or not all(isinstance(t, str) for t in self.tags):
            raise ValueError("`tags` must be a tuple of strings.")
        if not isinstance(self.source, str):
            raise ValueError("`source` must be a string.")


@dataclass(frozen=True, slots=True)
class IndexedChunk:
    """Fragmento indexado con trazabilidad exacta (*provenance*) hacia su `CatalogEntry`.

    Invariante:
        `entry.content[chunk.char_start:chunk.char_end] == chunk.text`
    """

    chunk_id: str
    doc_id: str
    chunk_index: int
    text: str
    char_start: int
    char_end: int
    section: str = ""
    title: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.chunk_id, str) or not self.chunk_id.strip():
            raise ValueError("`chunk_id` must be a non-empty string.")
        if not isinstance(self.doc_id, str) or not self.doc_id.strip():
            raise ValueError("`doc_id` must be a non-empty string.")
        _require_non_neg_int(self.chunk_index, "chunk_index")
        if not isinstance(self.text, str):
            raise ValueError("`text` must be a string.")
        _require_non_neg_int(self.char_start, "char_start")
        _require_non_neg_int(self.char_end, "char_end")
        if self.char_end < self.char_start:
            raise ValueError("`char_end` must be >= `char_start`.")
        if len(self.text) != self.char_end - self.char_start:
            raise ValueError("`len(text)` must equal `char_end - char_start`.")
        if not isinstance(self.section, str):
            raise ValueError("`section` must be a string.")
        if not isinstance(self.title, str):
            raise ValueError("`title` must be a string.")


@dataclass(frozen=True, slots=True)
class SearchHit:
    """Resultado normalizado emitido por BM25, búsqueda densa o fusión híbrida RRF."""

    doc_id: str
    chunk_id: str
    score: float
    rank: int
    text: str
    section: str = ""
    title: str = ""
    char_start: int = 0
    char_end: int = 0
    retriever: RetrieverMode = "hybrid"
    bm25_rank: int | None = None
    dense_rank: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.doc_id, str) or not self.doc_id.strip():
            raise ValueError("`doc_id` must be a non-empty string.")
        if not isinstance(self.chunk_id, str) or not self.chunk_id.strip():
            raise ValueError("`chunk_id` must be a non-empty string.")
        if (
            isinstance(self.score, bool)
            or not isinstance(self.score, (int, float))
            or not math.isfinite(float(self.score))
        ):
            raise ValueError(f"`score` must be a finite number, got {self.score!r}.")
        _require_positive_int(self.rank, "rank")
        if not isinstance(self.text, str):
            raise ValueError("`text` must be a string.")
        if not isinstance(self.section, str):
            raise ValueError("`section` must be a string.")
        if not isinstance(self.title, str):
            raise ValueError("`title` must be a string.")
        _require_non_neg_int(self.char_start, "char_start")
        _require_non_neg_int(self.char_end, "char_end")
        if self.char_end < self.char_start:
            raise ValueError("`char_end` must be >= `char_start`.")
        if self.retriever not in VALID_RETRIEVERS:
            raise ValueError(
                f"Invalid retriever {self.retriever!r}; expected one of {sorted(VALID_RETRIEVERS)}."
            )
        if self.bm25_rank is not None:
            _require_positive_int(self.bm25_rank, "bm25_rank")
        if self.dense_rank is not None:
            _require_positive_int(self.dense_rank, "dense_rank")


@dataclass(frozen=True, slots=True)
class EvalMetrics:
    """Resumen científico de evaluación sobre un conjunto de consultas y qrels."""

    recall_at_k: float
    mrr: float
    k: int
    num_queries: int
    skipped_queries: int = 0

    def __post_init__(self) -> None:
        _require_unit_float(self.recall_at_k, "recall_at_k")
        _require_unit_float(self.mrr, "mrr")
        _require_positive_int(self.k, "k")
        _require_non_neg_int(self.num_queries, "num_queries")
        _require_non_neg_int(self.skipped_queries, "skipped_queries")


class Embedder(Protocol):
    """Protocolo desacoplado tipo bi-encoder (DPR / SentenceTransformers) para índice denso."""

    def embed_texts(self, texts: Sequence[str]) -> NDArray[np.float64]:
        """Codifica un lote de pasajes en una matriz 2D `(N, D)`."""
        ...

    def embed_query(self, query: str) -> NDArray[np.float64]:
        """Codifica una consulta en un vector 1D `(D,)` o 2D `(1, D)`."""
        ...


# ---------------------------------------------------------------------------
# Etapa 1: Chunker con Provenance e Invariante raw[start:end]
# ---------------------------------------------------------------------------


def chunk_entry(
    entry: CatalogEntry,
    *,
    chunk_size: int = 400,
    overlap: int = 80,
) -> list[IndexedChunk]:
    """Fragmenta un `CatalogEntry` respetando fronteras seguras y trazabilidad exacta.

    Reglas:
    - Valida `chunk_size > 0` y `0 <= overlap < chunk_size` lanzando `ValueError`.
    - Si `entry.content` está vacío o solo contiene espacios, retorna `[]`.
    - Cada `IndexedChunk` lleva `chunk_id = f"{entry.doc_id}#c{chunk_index}"`, `section`
      (encabezado Markdown `#` activo al inicio del chunk, ignorando `#` dentro de
      bloques de código cercados), y satisface `entry.content[char_start:char_end] == text`.
    - Soporta palabras o URLs más largas que `chunk_size` sin caer en bucles infinitos.
    """
    raise NotImplementedError("TODO (Etapa 1): Implementa chunk_entry en starter.py")


def chunk_catalog(
    entries: Sequence[CatalogEntry],
    *,
    chunk_size: int = 400,
    overlap: int = 80,
) -> list[IndexedChunk]:
    """Fragmenta un catálogo completo verificando que no existan `doc_id` duplicados."""
    raise NotImplementedError("TODO (Etapa 1): Implementa chunk_catalog en starter.py")


# ---------------------------------------------------------------------------
# Etapa 2: Índice BM25 Desde Cero
# ---------------------------------------------------------------------------


def tokenize(text: str) -> list[str]:
    """Tokeniza texto en minúsculas preservando identificadores alfanuméricos y `_`."""
    raise NotImplementedError("TODO (Etapa 2): Implementa tokenize en starter.py")


class BM25Index:
    """Índice léxico Okapi BM25 con saturación TF, normalización por longitud e IDF suavizado."""

    def __init__(
        self,
        chunks: Sequence[IndexedChunk],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        raise NotImplementedError("TODO (Etapa 2): Implementa BM25Index.__init__ en starter.py")

    def idf(self, term: str) -> float:
        """Retorna el IDF suavizado `ln(1 + (N - df + 0.5) / (df + 0.5))` (> 0)."""
        raise NotImplementedError("TODO (Etapa 2): Implementa BM25Index.idf en starter.py")

    def score_all(self, query: str) -> list[float]:
        """Calcula el puntaje BM25 de `query` contra cada chunk indexado en orden."""
        raise NotImplementedError("TODO (Etapa 2): Implementa BM25Index.score_all en starter.py")

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        deduplicate: bool = True,
    ) -> list[SearchHit]:
        """Retorna los mejores chunks con `score > 0.0` ordenados deterministamente."""
        raise NotImplementedError("TODO (Etapa 2): Implementa BM25Index.search en starter.py")


# ---------------------------------------------------------------------------
# Etapa 3: Índice Denso Vectorizado en NumPy
# ---------------------------------------------------------------------------


def l2_normalize(vectors: NDArray[np.float64]) -> NDArray[np.float64]:
    """Normaliza L2 un vector 1D `(D,)` o matriz 2D `(N, D)` preservando ceros sin NaN."""
    raise NotImplementedError("TODO (Etapa 3): Implementa l2_normalize en starter.py")


class DenseVectorIndex:
    """Índice vectorial denso vectorizado en NumPy con similitud coseno segura."""

    def __init__(self, chunks: Sequence[IndexedChunk], embedder: Embedder) -> None:
        raise NotImplementedError(
            "TODO (Etapa 3): Implementa DenseVectorIndex.__init__ en starter.py"
        )

    def score_all(self, query: str) -> NDArray[np.float64]:
        """Calcula la similitud coseno vectorizada entre `query` y todos los chunks."""
        raise NotImplementedError(
            "TODO (Etapa 3): Implementa DenseVectorIndex.score_all en starter.py"
        )

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        deduplicate: bool = True,
    ) -> list[SearchHit]:
        """Retorna los `top_k` chunks más cercanos por similitud coseno sin NaNs."""
        raise NotImplementedError("TODO (Etapa 3): Implementa DenseVectorIndex.search en starter.py")


# ---------------------------------------------------------------------------
# Etapa 4: Fusión Híbrida RRF + Deduplicación + Hot-Swapping
# ---------------------------------------------------------------------------


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[SearchHit]],
    *,
    k: int = 60,
    top_k: int | None = None,
    deduplicate: bool = True,
) -> list[SearchHit]:
    """Fusiona múltiples rankings usando Reciprocal Rank Fusion (`1 / (k + rank)`).

    Reglas:
    - Valida `k > 0`. Si `top_k is not None and top_k <= 0`, retorna `[]`.
    - Deduplica cada lista de entrada preservando la mejor posición antes de sumar,
      evitando auto-inflación por múltiples chunks del mismo `doc_id` cuando
      `deduplicate=True`.
    - Incluye documentos presentes en una sola rama (no exige intersección).
    - Ordena deterministamente por `(-rrf_score, doc_id, chunk_id)` y asigna
      `retriever="hybrid"`, `bm25_rank` y `dense_rank`.
    """
    raise NotImplementedError("TODO (Etapa 4): Implementa reciprocal_rank_fusion en starter.py")


class HybridCatalogSearch:
    """Motor híbrido BM25 + Denso (RRF) con *hot-swapping* atómico y benchmark científico."""

    def __init__(
        self,
        embedder: Embedder,
        *,
        entries: Sequence[CatalogEntry] = (),
        chunk_size: int = 400,
        overlap: int = 80,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
        rrf_k: int = 60,
        index_version: str = "v1",
    ) -> None:
        _require_positive_int(chunk_size, "chunk_size")
        _require_non_neg_int(overlap, "overlap")
        if overlap >= chunk_size:
            raise ValueError(f"`overlap` ({overlap}) must be < `chunk_size` ({chunk_size}).")
        _require_non_neg_float(bm25_k1, "bm25_k1")
        _require_unit_float(bm25_b, "bm25_b")
        _require_positive_int(rrf_k, "rrf_k")
        if not isinstance(index_version, str) or not index_version.strip():
            raise ValueError("`index_version` must be a non-empty string.")

        self._embedder = embedder
        self._chunk_size = chunk_size
        self._overlap = overlap
        self._bm25_k1 = float(bm25_k1)
        self._bm25_b = float(bm25_b)
        self._rrf_k = rrf_k
        self._lock = threading.RLock()
        self._index_version = index_version
        self._swap_count = 0

        if entries:
            self.swap_index(entries, version=index_version)

    @property
    def index_version(self) -> str:
        """Etiqueta de versión del snapshot de índice actualmente activo."""
        raise NotImplementedError("TODO (Etapa 4): Implementa index_version en starter.py")

    @property
    def swap_count(self) -> int:
        """Número de reemplazos (*hot-swaps*) completados tras la inicialización."""
        raise NotImplementedError("TODO (Etapa 4): Implementa swap_count en starter.py")

    @property
    def chunks(self) -> tuple[IndexedChunk, ...]:
        """Instantánea inmutable de los chunks actualmente indexados."""
        raise NotImplementedError("TODO (Etapa 4): Implementa chunks en starter.py")

    @property
    def num_docs(self) -> int:
        """Cantidad de `CatalogEntry` en el snapshot activo."""
        raise NotImplementedError("TODO (Etapa 4): Implementa num_docs en starter.py")

    @property
    def num_chunks(self) -> int:
        """Cantidad de `IndexedChunk` en el snapshot activo."""
        raise NotImplementedError("TODO (Etapa 4): Implementa num_chunks en starter.py")

    def swap_index(
        self,
        entries: Sequence[CatalogEntry],
        *,
        version: str | None = None,
    ) -> str:
        """Construye un nuevo índice completo y reemplaza el snapshot activo atómicamente.

        Si falla la validación o la generación de embeddings, el índice anterior debe
        permanecer completamente intacto.
        """
        raise NotImplementedError("TODO (Etapa 4): Implementa swap_index en starter.py")

    def search_bm25(
        self,
        query: str,
        *,
        top_k: int = 5,
        deduplicate: bool = True,
    ) -> list[SearchHit]:
        """Ejecuta búsqueda puramente léxica sobre el índice BM25 activo."""
        raise NotImplementedError("TODO (Etapa 4): Implementa search_bm25 en starter.py")

    def search_dense(
        self,
        query: str,
        *,
        top_k: int = 5,
        deduplicate: bool = True,
    ) -> list[SearchHit]:
        """Ejecuta búsqueda puramente semántica sobre el índice vectorial activo."""
        raise NotImplementedError("TODO (Etapa 4): Implementa search_dense en starter.py")

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        rrf_k: int | None = None,
        candidate_k: int | None = None,
    ) -> list[SearchHit]:
        """Ejecuta búsqueda híbrida combinando BM25 y Denso mediante RRF deduplicado por `doc_id`."""
        raise NotImplementedError("TODO (Etapa 4): Implementa search en starter.py")

    # -----------------------------------------------------------------------
    # Etapa 5: Evaluación Científica (Recall@k, MRR) y Benchmark Ablation
    # -----------------------------------------------------------------------

    def evaluate(
        self,
        eval_cases: Sequence[tuple[str, AbstractSet[str]]],
        *,
        k: int = 5,
        mode: RetrieverMode = "hybrid",
    ) -> EvalMetrics:
        """Evalúa el modo indicado (`bm25`, `dense` o `hybrid`) con `Recall@k` y `MRR`."""
        raise NotImplementedError("TODO (Etapa 5): Implementa evaluate en starter.py")

    def benchmark(
        self,
        eval_cases: Sequence[tuple[str, AbstractSet[str]]],
        *,
        k: int = 5,
    ) -> dict[str, EvalMetrics]:
        """Compara `bm25`, `dense` y `hybrid` sobre el mismo conjunto de evaluación."""
        raise NotImplementedError("TODO (Etapa 5): Implementa benchmark en starter.py")


# ---------------------------------------------------------------------------
# Etapa 5: Funciones Puras de Métricas Recall@k y MRR
# ---------------------------------------------------------------------------


def deduplicate_doc_ids(doc_ids: Iterable[str]) -> list[str]:
    """Deduplica identificadores de documento preservando su orden de aparición."""
    raise NotImplementedError("TODO (Etapa 5): Implementa deduplicate_doc_ids en starter.py")


def compute_recall_at_k(
    retrieved_doc_ids: Sequence[str],
    relevant_doc_ids: AbstractSet[str],
    k: int,
) -> float:
    """Calcula `Recall@k` deduplicando `retrieved_doc_ids` antes de cortar `[:k]`.

    Si `k <= 0` o `relevant_doc_ids` está vacío, retorna `0.0` sin `ZeroDivisionError`.
    """
    raise NotImplementedError("TODO (Etapa 5): Implementa compute_recall_at_k en starter.py")


def compute_reciprocal_rank(
    retrieved_doc_ids: Sequence[str],
    relevant_doc_ids: AbstractSet[str],
    k: int,
) -> float:
    """Calcula `Reciprocal Rank @ k` usando únicamente la primera posición relevante.

    Deduplica `retrieved_doc_ids` preservando el orden antes de cortar `[:k]`.
    Retorna `0.0` si `k <= 0`, `relevant_doc_ids` está vacío o no hay aciertos en el Top-k.
    """
    raise NotImplementedError("TODO (Etapa 5): Implementa compute_reciprocal_rank en starter.py")


def evaluate_retrieval(
    eval_cases: Sequence[tuple[str, AbstractSet[str]]],
    search_fn: Callable[[str, int], Sequence[SearchHit]],
    *,
    k: int = 5,
) -> EvalMetrics:
    """Evalúa `search_fn(query, k)` promediando `Recall@k` y `MRR` sobre qrels válidos.

    Las consultas con `relevant_doc_ids` vacío se excluyen del promedio (contabilizadas en
    `skipped_queries`) para no contaminar con `0/0` ni `1.0` artificial.
    """
    raise NotImplementedError("TODO (Etapa 5): Implementa evaluate_retrieval en starter.py")
