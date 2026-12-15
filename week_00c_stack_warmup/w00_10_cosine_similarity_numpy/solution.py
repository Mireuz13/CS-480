"""Solución de referencia para w00_10: Similitud Coseno Vectorizada con NumPy."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt


@dataclass(frozen=True, slots=True)
class SearchMatch:
    """Resultado individual de similitud vectorial para un documento."""

    index: int
    score: float


def cosine_similarities(
    query: npt.ArrayLike,
    documents: npt.ArrayLike,
) -> npt.NDArray[np.float64]:
    """Calcula la similitud coseno vectorizada entre `query` `(D,)` y `documents` `(N, D)`."""
    q_arr = np.asarray(query, dtype=np.float64)
    docs_arr = np.asarray(documents, dtype=np.float64)

    if q_arr.ndim != 1 or q_arr.size == 0:
        raise ValueError(f"`query` must be a non-empty 1D vector, got shape {q_arr.shape}.")
    if docs_arr.ndim != 2:
        raise ValueError(f"`documents` must be a 2D matrix, got shape {docs_arr.shape}.")
    if docs_arr.shape[1] != q_arr.shape[0]:
        raise ValueError(
            f"Dimension mismatch: query has dim {q_arr.shape[0]}, "
            f"but documents have dim {docs_arr.shape[1]}."
        )
    if not np.all(np.isfinite(q_arr)) or not np.all(np.isfinite(docs_arr)):
        raise ValueError("Vectors must contain only finite numeric values.")

    if docs_arr.shape[0] == 0:
        return np.empty(0, dtype=np.float64)

    q_norm = float(np.linalg.norm(q_arr))
    if q_norm == 0.0:
        return np.zeros(docs_arr.shape[0], dtype=np.float64)

    dots = docs_arr @ q_arr
    doc_norms = np.linalg.norm(docs_arr, axis=1)
    denom = doc_norms * q_norm

    scores = np.zeros(docs_arr.shape[0], dtype=np.float64)
    np.divide(dots, denom, out=scores, where=denom > 0.0)
    clipped: npt.NDArray[np.float64] = np.clip(scores, -1.0, 1.0)
    return clipped


def top_k_cosine(
    query: npt.ArrayLike,
    documents: npt.ArrayLike,
    k: int = 5,
) -> list[SearchMatch]:
    """Retorna los `top_k` documentos más similares a `query` ordenados descendentemente."""
    if k < 0:
        raise ValueError(f"`k` must be non-negative, got {k}.")

    scores = cosine_similarities(query, documents)
    if k == 0 or scores.size == 0:
        return []

    order = np.argsort(-scores, kind="stable")
    limit = min(k, int(scores.size))
    return [SearchMatch(index=int(idx), score=float(scores[idx])) for idx in order[:limit]]
