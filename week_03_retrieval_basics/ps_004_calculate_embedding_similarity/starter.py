"""#04: Calculate Embedding Similarity (ps_004_calculate_embedding_similarity).

Semana: week_03_retrieval_basics
Modo: implement | Stack: numpy | Dificultad: easy

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_03_retrieval_basics/ps_004_calculate_embedding_similarity/test_solution.py -v
"""
from __future__ import annotations

import numpy as np
import numpy.typing as npt


def dot_product(a: npt.ArrayLike, b: npt.ArrayLike) -> float:
    """Calcula el producto punto exacto entre dos vectores 1D de igual dimensión.

    Ejemplo:
        >>> dot_product([1.0, 2.0, 3.0], [4.0, -1.0, 2.0])
        8.0

    Args:
        a: Vector 1D no vacío de valores finitos.
        b: Vector 1D no vacío de igual longitud que `a` y valores finitos.

    Returns:
        Producto escalar como `float`.

    Raises:
        ValueError: Si algún vector no es 1D, está vacío, tiene valores no finitos
            (`NaN`/`Inf`) o si `len(a) != len(b)`.
    """
    raise NotImplementedError("TODO: Implementa dot_product en starter.py")


def cosine_similarity(a: npt.ArrayLike, b: npt.ArrayLike) -> float:
    """Calcula la similitud coseno segura entre dos vectores 1D.

    Si alguno de los dos vectores tiene norma L2 igual a cero, retorna `0.0`
    sin producir `NaN` ni advertencias numéricas. El resultado válido se acota
    al rango `[-1.0, 1.0]`.

    Ejemplo:
        >>> cosine_similarity([3.0, 4.0], [6.0, 8.0])
        1.0
        >>> cosine_similarity([0.0, 0.0], [1.0, 2.0])
        0.0

    Args:
        a: Vector 1D no vacío de valores finitos.
        b: Vector 1D no vacío de igual longitud que `a` y valores finitos.

    Returns:
        Similitud coseno en `[-1.0, 1.0]` (o `0.0` si alguna norma es cero).

    Raises:
        ValueError: Si las dimensiones son incompatibles, algún vector es inválido
            o existen valores no finitos.
    """
    raise NotImplementedError("TODO: Implementa cosine_similarity en starter.py")


def pairwise_cosine_matrix(
    queries: npt.ArrayLike,
    documents: npt.ArrayLike,
) -> npt.NDArray[np.float64]:
    """Calcula de forma vectorizada la matriz `(Q, N)` de similitud coseno por pares.

    Reglas:
    - `queries` debe tener forma `(Q, D)` y `documents` forma `(N, D)` con `D > 0`.
    - Debe estar 100% vectorizada en NumPy (sin bucles Python sobre filas/columnas).
    - Cualquier fila con norma cero debe producir `0.0` en sus similitudes sin `NaN`
      ni `RuntimeWarning`.

    Ejemplo:
        >>> pairwise_cosine_matrix([[1.0, 0.0]], [[1.0, 0.0], [0.0, 1.0]]).tolist()
        [[1.0, 0.0]]

    Args:
        queries: Matriz 2D de consultas `(Q, D)`.
        documents: Matriz 2D de documentos `(N, D)`.

    Returns:
        Matriz `np.ndarray` de `dtype=np.float64` y forma `(Q, N)` con valores en `[-1.0, 1.0]`.

    Raises:
        ValueError: Si alguna entrada no es 2D, `D == 0`, las columnas `D` no coinciden
            o hay valores no finitos (`NaN`/`Inf`).
    """
    raise NotImplementedError("TODO: Implementa pairwise_cosine_matrix en starter.py")
