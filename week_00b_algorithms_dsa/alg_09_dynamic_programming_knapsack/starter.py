"""alg_09: Context Packing con Knapsack 0/1 (alg_09_dynamic_programming_knapsack).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `pack_context_knapsack` respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_09_dynamic_programming_knapsack/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ContextDocument:
    """Documento candidato para ser empaquetado en la ventana de contexto."""

    doc_id: str
    tokens: int
    score: float
    content: str = ""


def pack_context_knapsack(
    documents: Sequence[ContextDocument],
    token_budget: int,
) -> tuple[float, list[ContextDocument]]:
    """Selecciona el subconjunto óptimo de documentos mediante DP 0/1 dentro de `token_budget`.

    Reglas:
    - No uses una heurística greedy: debe encontrar la solución exacta 0/1 Knapsack.
    - Si `token_budget < 0` (o `bool`), o si algún documento tiene `tokens < 0` (o `bool`)
      o `score < 0` / no finito, lanza `ValueError`.
    - Conserva el orden original de `documents` en la lista devuelta `selected_docs`.

    Args:
        documents: Secuencia ordenada de `ContextDocument` candidatos.
        token_budget: Presupuesto máximo entero de tokens (`>= 0`).

    Returns:
        Tupla `(max_score, selected_docs)` con puntaje total óptimo y documentos elegidos.

    Raises:
        ValueError: Si el presupuesto o algún documento tiene valores negativos o inválidos.
    """
    raise NotImplementedError("TODO: Implementa pack_context_knapsack en starter.py")
