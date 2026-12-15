"""w00_10: Similitud Coseno Vectorizada con NumPy (w00_10_cosine_similarity_numpy).

Semana: week_00c_stack_warmup
Modo: implement | Stack: numpy | Dificultad: warmup

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_10_cosine_similarity_numpy/test_solution.py -v
"""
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
    """Calcula la similitud coseno vectorizada entre `query` `(D,)` y `documents` `(N, D)`.

    Reglas:
    - Prohibido usar bucles `for` o `while`: usa operaciones vectorizadas de NumPy
      (`@` / `np.dot`, `np.linalg.norm`, `np.divide(..., where=...)`).
    - Valida dimensiones y finitud (`ValueError` si `query.ndim != 1`, `query.size == 0`,
      `documents.ndim != 2`, `documents.shape[1] != query.shape[0]`, o si hay `NaN`/`Inf`).
    - Si `documents.shape[0] == 0`, devuelve un `ndarray` vacío de `float64` con forma `(0,)`.
    - Si `query` o alguna fila de `documents` tiene norma `0.0`, su similitud debe ser `0.0`
      sin generar `NaN`, `ZeroDivisionError` ni `RuntimeWarning`.
    - Limita el resultado a `[-1.0, 1.0]` con `np.clip` para absorber deriva numérica flotante.

    Args:
        query: Vector de consulta de forma `(D,)`.
        documents: Matriz de embeddings de documentos de forma `(N, D)`.

    Returns:
        Arreglo `np.ndarray` de `float64` y forma `(N,)` con las similitudes coseno.
    """
    raise NotImplementedError("TODO: Implementa cosine_similarities en starter.py")


def top_k_cosine(
    query: npt.ArrayLike,
    documents: npt.ArrayLike,
    k: int = 5,
) -> list[SearchMatch]:
    """Retorna los `top_k` documentos más similares a `query` ordenados descendentemente.

    Reglas:
    - Lanza `ValueError` si `k < 0`.
    - Si `k == 0` o no hay documentos, retorna `[]` (sin omitir validación de dimensiones).
    - Ordena por `score` descendente; en empates exactos, conserva primero el menor `index`.

    Args:
        query: Vector de consulta `(D,)`.
        documents: Matriz de documentos `(N, D)`.
        k: Cantidad máxima de resultados a devolver.

    Returns:
        Lista ordenada de `SearchMatch(index, score)`.
    """
    raise NotImplementedError("TODO: Implementa top_k_cosine en starter.py")
