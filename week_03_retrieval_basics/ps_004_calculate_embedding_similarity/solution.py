"""Solución de referencia para #04: Calculate Embedding Similarity."""
from __future__ import annotations

import numpy as np
import numpy.typing as npt


def _as_finite_1d(vector: npt.ArrayLike, *, name: str) -> npt.NDArray[np.float64]:
    """Convierte a arreglo NumPy 1D no vacío de float64 validando finitud."""
    arr = np.asarray(vector, dtype=np.float64)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError(f"`{name}` must be a non-empty 1D vector, got shape {arr.shape}.")
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"`{name}` must contain only finite numeric values.")
    return arr


def _as_finite_2d(matrix: npt.ArrayLike, *, name: str) -> npt.NDArray[np.float64]:
    """Convierte a arreglo NumPy 2D con dimensión de embedding > 0 validando finitud."""
    arr = np.asarray(matrix, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] == 0:
        raise ValueError(
            f"`{name}` must be a 2D matrix with non-zero embedding dimension, got shape {arr.shape}."
        )
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"`{name}` must contain only finite numeric values.")
    return arr


def _validate_same_1d_dim(a: npt.NDArray[np.float64], b: npt.NDArray[np.float64]) -> None:
    """Valida que dos vectores 1D compartan dimensión."""
    if a.shape[0] != b.shape[0]:
        raise ValueError(
            f"Dimension mismatch: vector `a` has dim {a.shape[0]}, but `b` has dim {b.shape[0]}."
        )


def dot_product(a: npt.ArrayLike, b: npt.ArrayLike) -> float:
    """Calcula el producto escalar entre dos vectores 1D de igual dimensión."""
    vec_a = _as_finite_1d(a, name="a")
    vec_b = _as_finite_1d(b, name="b")
    _validate_same_1d_dim(vec_a, vec_b)
    return float(np.dot(vec_a, vec_b))


def cosine_similarity(a: npt.ArrayLike, b: npt.ArrayLike) -> float:
    """Calcula la similitud coseno segura entre dos vectores 1D sin emitir NaN."""
    vec_a = _as_finite_1d(a, name="a")
    vec_b = _as_finite_1d(b, name="b")
    _validate_same_1d_dim(vec_a, vec_b)

    norm_a = float(np.linalg.norm(vec_a))
    norm_b = float(np.linalg.norm(vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    raw_cosine = float(np.dot(vec_a, vec_b)) / (norm_a * norm_b)
    clipped = float(np.clip(raw_cosine, -1.0, 1.0))
    return 0.0 if clipped == 0.0 else clipped


def pairwise_cosine_matrix(
    queries: npt.ArrayLike,
    documents: npt.ArrayLike,
) -> npt.NDArray[np.float64]:
    """Calcula de forma vectorizada la matriz `(Q, N)` de similitud coseno por pares."""
    q_arr = _as_finite_2d(queries, name="queries")
    d_arr = _as_finite_2d(documents, name="documents")
    if q_arr.shape[1] != d_arr.shape[1]:
        raise ValueError(
            f"Dimension mismatch: `queries` has dim {q_arr.shape[1]}, "
            f"but `documents` has dim {d_arr.shape[1]}."
        )

    num_queries = q_arr.shape[0]
    num_docs = d_arr.shape[0]
    if num_queries == 0 or num_docs == 0:
        return np.empty((num_queries, num_docs), dtype=np.float64)

    q_norms = np.linalg.norm(q_arr, axis=1, keepdims=True)
    d_norms = np.linalg.norm(d_arr, axis=1, keepdims=True)
    denom = q_norms @ d_norms.T
    dots = q_arr @ d_arr.T

    scores = np.zeros((num_queries, num_docs), dtype=np.float64)
    np.divide(dots, denom, out=scores, where=denom > 0.0)
    clipped: npt.NDArray[np.float64] = np.clip(scores, -1.0, 1.0)
    return clipped
