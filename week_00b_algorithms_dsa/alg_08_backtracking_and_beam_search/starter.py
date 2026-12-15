"""alg_08: Backtracking con Poda y Beam Search (alg_08_backtracking_and_beam_search).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `solve_constrained_plan` y `beam_search` respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_08_backtracking_and_beam_search/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TypeVar

S = TypeVar("S")


@dataclass(frozen=True, slots=True)
class PlanStep:
    """Opción candidata para una etapa de un plan multi-paso."""

    name: str
    cost: float
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PlanConstraints:
    """Restricciones declarativas y de prefijo para planificación con backtracking."""

    required_tags: tuple[str, ...] = ()
    forbidden_pairs: tuple[tuple[str, str], ...] = ()
    dependencies: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    prefix_predicate: Callable[[tuple[PlanStep, ...]], bool] | None = None


def solve_constrained_plan(
    steps: Sequence[Sequence[PlanStep]],
    max_budget: float,
    constraints: PlanConstraints | None = None,
) -> list[PlanStep] | None:
    """Encuentra el primer plan válido eligiendo una opción por etapa mediante backtracking con poda.

    Reglas y podas tempranas:
    - Si `max_budget < 0` o cualquier `PlanStep.cost < 0` (o no finito), lanza `ValueError`.
    - Si alguna etapa en `steps` no tiene opciones, retorna `None`.
    - Poda por presupuesto: `costo_actual + costo_opcion + costo_min_restante > max_budget`.
    - Poda por conflictos (`forbidden_pairs`, simétrico) y `dependencies` (nombres previos requeridos).
    - Poda por `required_tags`: descarta ramas si las tags restantes no alcanzan para cubrir lo faltante.
    - Poda por `prefix_predicate(tuple(prefijo))` en cada paso si está definido.

    Args:
        steps: Secuencia de etapas, cada una con sus opciones `PlanStep`.
        max_budget: Presupuesto máximo permitido para la suma de costos.
        constraints: Restricciones opcionales del plan.

    Returns:
        Lista de `PlanStep` seleccionados (uno por etapa) o `None` si no hay solución.
    """
    raise NotImplementedError("TODO: Implementa solve_constrained_plan en starter.py")


def beam_search(
    initial_state: S,
    expand_fn: Callable[[S], Iterable[S]],
    score_fn: Callable[[S], float],
    beam_width: int,
    max_depth: int,
    is_goal: Callable[[S], bool],
) -> list[tuple[float, list[S]]]:
    """Ejecuta Beam Search estilo Tree of Thoughts devolviendo los top-k caminos solución.

    Reglas:
    - Si `beam_width <= 0` o `max_depth < 0`, lanza `ValueError`.
    - Si `is_goal(initial_state)` es verdadero, retorna `[(float(score_fn(initial_state)), [initial_state])]`.
    - En cada profundidad `1 .. max_depth`, expande los `beam_width` mejores estados activos,
      registra los hijos que cumplen `is_goal(child)` en el pool de soluciones (sin re-expandirlos)
      y conserva únicamente los `beam_width` mejores estados no-goal para la siguiente capa.
    - Retorna hasta `beam_width` tuplas `(score, path)` ordenadas de mayor a menor `score`
      (desempate estable por orden de generación).

    Args:
        initial_state: Estado raíz de búsqueda.
        expand_fn: Genera estados sucesores a partir de un estado dado.
        score_fn: Evalúa la calidad escalar de un estado (mayor es mejor).
        beam_width: Ancho del haz (`k >= 1`).
        max_depth: Profundidad máxima de expansión (`>= 0`).
        is_goal: Predicado que identifica estados objetivo/solución.

    Returns:
        Lista ordenada con hasta `beam_width` tuplas `(score, path)` de soluciones alcanzadas.
    """
    raise NotImplementedError("TODO: Implementa beam_search en starter.py")
