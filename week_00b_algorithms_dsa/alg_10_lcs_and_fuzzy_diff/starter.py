"""alg_10: LCS, Levenshtein y Parches Tolerantes a Drift (alg_10_lcs_and_fuzzy_diff).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `lcs_length_and_sequence`, `levenshtein_distance` y `apply_fuzzy_patch`.
Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_10_lcs_and_fuzzy_diff/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def lcs_length_and_sequence(a: Sequence[T], b: Sequence[T]) -> tuple[int, list[T]]:
    """Calcula la longitud y una Subsecuencia Común Más Larga (LCS) entre `a` y `b`.

    Args:
        a: Primera secuencia (`str`, `list`, `tuple`, etc.).
        b: Segunda secuencia del mismo tipo de elementos.

    Returns:
        Tupla `(length, sequence)` donde `sequence` es una `list[T]` con `len(sequence) == length`.
    """
    raise NotImplementedError("TODO: Implementa lcs_length_and_sequence en starter.py")


def levenshtein_distance(s1: Sequence[T], s2: Sequence[T]) -> int:
    """Calcula la distancia de edición de Levenshtein (inserción, borrado, sustitución = 1).

    Args:
        s1: Primera secuencia.
        s2: Segunda secuencia.

    Returns:
        Número mínimo entero de operaciones de edición para transformar `s1` en `s2`.
    """
    raise NotImplementedError("TODO: Implementa levenshtein_distance en starter.py")


def apply_fuzzy_patch(
    lines: Sequence[str],
    target_block: Sequence[str],
    replacement_block: Sequence[str],
    max_distance: int,
) -> list[str]:
    """Aplica un parche buscando la ventana contigua de `lines` más cercana a `target_block`.

    La distancia se mide con `levenshtein_distance` sobre `"\\n".join(window)` vs.
    `"\\n".join(target_block)`.

    Reglas:
    - Si `max_distance < 0` o `target_block` está vacío, lanza `ValueError`.
    - Si ninguna ventana contigua tiene distancia `<= max_distance`, lanza `ValueError`.
    - Si dos o más ventanas empatan en la distancia mínima `<= max_distance` (ambigüedad),
      lanza `ValueError`.
    - Retorna una nueva `list[str]` sin mutar `lines`.

    Args:
        lines: Líneas actuales del archivo.
        target_block: Bloque objetivo esperado (posiblemente con drift).
        replacement_block: Líneas de reemplazo (puede ser vacío para eliminar).
        max_distance: Distancia máxima de Levenshtein tolerada (`>= 0`).

    Returns:
        Nueva lista de líneas con la ventana ganadora reemplazada por `replacement_block`.

    Raises:
        ValueError: Si parámetros inválidos, sin coincidencia válida o coincidencia ambigua.
    """
    raise NotImplementedError("TODO: Implementa apply_fuzzy_patch en starter.py")
