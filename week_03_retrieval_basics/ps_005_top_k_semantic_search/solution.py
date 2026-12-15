"""Solución de referencia para #05: Build Top-K Semantic Search."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Resultado rankeado de búsqueda semántica."""

    doc_id: str
    score: float
    rank: int


def _validate_query(query_vec: npt.ArrayLike) -> npt.NDArray[np.float64]:
    """Valida y convierte `query_vec` en un vector 1D finito no vacío."""
    q_arr = np.asarray(query_vec, dtype=np.float64)
    if q_arr.ndim != 1 or q_arr.size == 0:
        raise ValueError(f"`query_vec` must be a non-empty 1D vector, got shape {q_arr.shape}.")
    if not np.all(np.isfinite(q_arr)):
        raise ValueError("`query_vec` must contain only finite numeric values.")
    return q_arr


def _validate_doc_ids(doc_ids: Sequence[str], existing: set[str] | None = None) -> list[str]:
    """Valida unicidad y tipo de `doc_ids`."""
    ids_list = list(doc_ids)
    seen: set[str] = set(existing) if existing is not None else set()
    for doc_id in ids_list:
        if not isinstance(doc_id, str) or not doc_id:
            raise ValueError(f"Each `doc_id` must be a non-empty str, got {doc_id!r}.")
        if doc_id in seen:
            raise ValueError(f"Duplicate `doc_id` detected: {doc_id!r}.")
        seen.add(doc_id)
    return ids_list


def _validate_docs_matrix(
    doc_vectors: npt.ArrayLike,
    num_ids: int,
    expected_dim: int,
) -> npt.NDArray[np.float64]:
    """Valida matriz `(N, D)` de embeddings documentales frente a `num_ids` y `expected_dim`."""
    docs_arr = np.asarray(doc_vectors, dtype=np.float64)
    if num_ids == 0 and docs_arr.ndim == 1 and docs_arr.size == 0:
        return np.empty((0, expected_dim), dtype=np.float64)
    if docs_arr.ndim != 2:
        raise ValueError(f"`doc_vectors` must be a 2D matrix, got shape {docs_arr.shape}.")
    if docs_arr.shape[0] != num_ids:
        raise ValueError(
            f"Row count mismatch: got {num_ids} doc_ids, "
            f"but `doc_vectors` has {docs_arr.shape[0]} rows."
        )
    if docs_arr.shape[1] != expected_dim:
        raise ValueError(
            f"Dimension mismatch: expected dim {expected_dim}, "
            f"but `doc_vectors` has dim {docs_arr.shape[1]}."
        )
    if not np.all(np.isfinite(docs_arr)):
        raise ValueError("`doc_vectors` must contain only finite numeric values.")
    return docs_arr


def _l2_normalize_rows_safe(matrix: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    """Normaliza filas L2 manteniendo en cero las filas de norma cero."""
    if matrix.shape[0] == 0:
        return matrix.copy()
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    out = np.zeros_like(matrix, dtype=np.float64)
    np.divide(matrix, norms, out=out, where=norms > 0.0)
    return out


def _l2_normalize_vec_safe(vector: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    """Normaliza un vector 1D manteniendo en cero si su norma es cero."""
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        return np.zeros_like(vector, dtype=np.float64)
    return vector / norm


def _rank_scores(
    doc_ids: Sequence[str],
    scores: npt.NDArray[np.float64],
    k: int,
    min_score: float | None,
) -> list[SearchResult]:
    """Filtra por `min_score`, ordena por `(-score, doc_id)` y recorta al Top-K."""
    if k <= 0 or len(doc_ids) == 0:
        return []

    clipped = np.clip(scores, -1.0, 1.0)
    candidates: list[tuple[str, float]] = []
    for doc_id, raw_score in zip(doc_ids, clipped.tolist(), strict=True):
        score = 0.0 if raw_score == 0.0 else float(raw_score)
        if min_score is not None and score < min_score:
            continue
        candidates.append((doc_id, score))

    candidates.sort(key=lambda item: (-item[1], item[0]))
    return [
        SearchResult(doc_id=doc_id, score=score, rank=rank)
        for rank, (doc_id, score) in enumerate(candidates[:k], start=1)
    ]


def top_k_search(
    query_vec: npt.ArrayLike,
    doc_vectors: npt.ArrayLike,
    doc_ids: Sequence[str],
    k: int = 5,
    min_score: float | None = None,
) -> list[SearchResult]:
    """Busca los `k` documentos más similares a `query_vec` usando coseno vectorizado."""
    if min_score is not None and not math.isfinite(min_score):
        raise ValueError(f"`min_score` must be finite when provided, got {min_score!r}.")

    q_arr = _validate_query(query_vec)
    ids_list = _validate_doc_ids(doc_ids)
    docs_arr = _validate_docs_matrix(doc_vectors, num_ids=len(ids_list), expected_dim=q_arr.shape[0])

    if k <= 0 or docs_arr.shape[0] == 0:
        return []

    q_norm = float(np.linalg.norm(q_arr))
    if q_norm == 0.0:
        scores = np.zeros(docs_arr.shape[0], dtype=np.float64)
    else:
        doc_norms = np.linalg.norm(docs_arr, axis=1)
        denom = doc_norms * q_norm
        dots = docs_arr @ q_arr
        scores = np.zeros(docs_arr.shape[0], dtype=np.float64)
        np.divide(dots, denom, out=scores, where=denom > 0.0)

    return _rank_scores(ids_list, scores, k=k, min_score=min_score)


class SemanticIndex:
    """Índice vectorial en memoria con normalización L2 y soporte para hot-swap."""

    def __init__(self, dimension: int | None = None) -> None:
        if dimension is not None and dimension <= 0:
            raise ValueError(f"`dimension` must be positive, got {dimension}.")
        self._fixed_dimension = dimension is not None
        self._dimension: int | None = dimension
        self._doc_ids: list[str] = []
        self._seen_ids: set[str] = set()
        self._unit_vectors: npt.NDArray[np.float64] | None = (
            np.empty((0, dimension), dtype=np.float64) if dimension is not None else None
        )

    def __len__(self) -> int:
        return len(self._doc_ids)

    @property
    def dimension(self) -> int | None:
        """Dimensión esperada de los embeddings en el índice, o `None` si aún no se infiere."""
        return self._dimension

    def add(self, doc_ids: Sequence[str], vectors: npt.ArrayLike) -> None:
        """Agrega un lote de documentos y vectores `(M, D)` al índice."""
        ids_list = _validate_doc_ids(doc_ids, existing=self._seen_ids)
        arr = np.asarray(vectors, dtype=np.float64)

        if len(ids_list) == 0:
            if arr.ndim == 1 and arr.size == 0:
                return
            if arr.ndim == 2 and arr.shape[0] == 0:
                if self._dimension is not None and arr.shape[1] != self._dimension:
                    raise ValueError(
                        f"Dimension mismatch: expected {self._dimension}, got {arr.shape[1]}."
                    )
                return
            raise ValueError(f"Row count mismatch: got 0 doc_ids for shape {arr.shape}.")

        if arr.ndim != 2 or arr.shape[1] == 0:
            raise ValueError(
                f"`vectors` must be a 2D matrix with non-zero dimension, got shape {arr.shape}."
            )
        if self._dimension is None:
            self._dimension = int(arr.shape[1])

        validated = _validate_docs_matrix(
            arr, num_ids=len(ids_list), expected_dim=self._dimension
        )
        normalized = _l2_normalize_rows_safe(validated)

        if self._unit_vectors is None or self._unit_vectors.shape[0] == 0:
            self._unit_vectors = normalized
        else:
            self._unit_vectors = np.vstack([self._unit_vectors, normalized])

        self._doc_ids.extend(ids_list)
        self._seen_ids.update(ids_list)

    def clear(self) -> None:
        """Vacía todos los documentos almacenados (hot-swap de índice)."""
        self._doc_ids.clear()
        self._seen_ids.clear()
        if self._fixed_dimension and self._dimension is not None:
            self._unit_vectors = np.empty((0, self._dimension), dtype=np.float64)
        else:
            self._dimension = None
            self._unit_vectors = None

    def search(
        self,
        query_vec: npt.ArrayLike,
        k: int = 5,
        min_score: float | None = None,
    ) -> list[SearchResult]:
        """Recupera los `top-k` resultados mediante producto punto sobre vectores unitarios."""
        if min_score is not None and not math.isfinite(min_score):
            raise ValueError(f"`min_score` must be finite when provided, got {min_score!r}.")

        q_arr = _validate_query(query_vec)
        if self._dimension is not None and q_arr.shape[0] != self._dimension:
            raise ValueError(
                f"Dimension mismatch: query has dim {q_arr.shape[0]}, "
                f"but index expects dim {self._dimension}."
            )

        if k <= 0 or len(self._doc_ids) == 0 or self._unit_vectors is None:
            return []

        unit_query = _l2_normalize_vec_safe(q_arr)
        scores = self._unit_vectors @ unit_query
        return _rank_scores(self._doc_ids, scores, k=k, min_score=min_score)
