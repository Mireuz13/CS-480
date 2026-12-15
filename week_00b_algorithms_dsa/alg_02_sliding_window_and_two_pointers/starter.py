"""alg_02: Ventana Deslizante y Dos Punteros (alg_02_sliding_window_and_two_pointers).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `chunk_tokens_with_overlap` y `longest_subarray_within_budget`
respetando las cotas de validación y complejidad O(N).

Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_02_sliding_window_and_two_pointers/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence


def chunk_tokens_with_overlap(
    tokens: Sequence[str],
    window_size: int,
    overlap: int = 0,
) -> list[list[str]]:
    """Divide `tokens` en ventanas de hasta `window_size` elementos con `overlap` compartido.

    Reglas:
    - Valida que `window_size >= 1` y `0 <= overlap < window_size` (lanza `ValueError` si no).
    - Si `tokens` está vacío, retorna `[]`.
    - Avanza con `stride = window_size - overlap` y se detiene en cuanto una ventana
      cubre el final de `tokens` (`start + window_size >= len(tokens)`), evitando emitir
      un fragmento final redundante ya incluido en la ventana previa.

    Ejemplo:
        >>> chunk_tokens_with_overlap(["a", "b", "c", "d", "e"], window_size=3, overlap=1)
        [['a', 'b', 'c'], ['c', 'd', 'e']]
    """
    raise NotImplementedError("TODO: Implementa chunk_tokens_with_overlap en starter.py")


def longest_subarray_within_budget(
    costs: Sequence[int],
    max_budget: int,
) -> tuple[int, int] | None:
    """Encuentra en O(N) el rango contiguo más largo cuya suma de costos <= `max_budget`.

    Usa el patrón de dos punteros (`left`, `right`) sobre costos no negativos.

    Args:
        costs: Secuencia de costos enteros no negativos (ej. tokens por mensaje).
        max_budget: Presupuesto máximo permitido (`>= 0`).

    Returns:
        Tupla semiabierta `(start, end)` tal que `costs[start:end]` maximiza `end - start`
        sujeto a `sum(costs[start:end]) <= max_budget` (en empate, el `start` más pequeño),
        o `None` si no existe ningún subarreglo no vacío válido.

    Raises:
        ValueError: Si `max_budget < 0` o algún costo en `costs` es negativo.
    """
    raise NotImplementedError("TODO: Implementa longest_subarray_within_budget en starter.py")
