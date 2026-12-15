"""Solución de referencia para alg_08: Backtracking con Poda y Beam Search."""
from __future__ import annotations

import math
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


def _build_conflict_map(
    forbidden_pairs: tuple[tuple[str, str], ...],
) -> dict[str, set[str]]:
    conflicts: dict[str, set[str]] = {}
    for left, right in forbidden_pairs:
        conflicts.setdefault(left, set()).add(right)
        conflicts.setdefault(right, set()).add(left)
    return conflicts


def solve_constrained_plan(
    steps: Sequence[Sequence[PlanStep]],
    max_budget: float,
    constraints: PlanConstraints | None = None,
) -> list[PlanStep] | None:
    """Encuentra el primer plan válido eligiendo una opción por etapa mediante backtracking con poda."""
    if not math.isfinite(max_budget) or max_budget < 0.0:
        raise ValueError(f"max_budget must be finite and >= 0, got {max_budget!r}.")

    for stage in steps:
        for step in stage:
            if not math.isfinite(step.cost) or step.cost < 0.0:
                raise ValueError(
                    f"PlanStep {step.name!r} has invalid cost {step.cost!r}; must be finite and >= 0."
                )

    cfg = constraints if constraints is not None else PlanConstraints()
    required_tags = set(cfg.required_tags)

    if not steps:
        if required_tags:
            return None
        if cfg.prefix_predicate is not None and not cfg.prefix_predicate(()):
            return None
        return []

    if any(len(stage) == 0 for stage in steps):
        return None

    num_stages = len(steps)
    suffix_min_cost: list[float] = [0.0] * (num_stages + 1)
    suffix_tags: list[set[str]] = [set() for _ in range(num_stages + 1)]

    for idx in range(num_stages - 1, -1, -1):
        stage_min = min(opt.cost for opt in steps[idx])
        suffix_min_cost[idx] = suffix_min_cost[idx + 1] + stage_min
        stage_tags = {tag for opt in steps[idx] for tag in opt.tags}
        suffix_tags[idx] = suffix_tags[idx + 1] | stage_tags

    if suffix_min_cost[0] > max_budget + 1e-12:
        return None
    if not required_tags.issubset(suffix_tags[0]):
        return None

    conflict_map = _build_conflict_map(cfg.forbidden_pairs)
    chosen_names: set[str] = set()
    path: list[PlanStep] = []

    def backtrack(idx: int, current_cost: float, current_tags: set[str]) -> list[PlanStep] | None:
        if idx == num_stages:
            if required_tags.issubset(current_tags):
                return list(path)
            return None

        for option in steps[idx]:
            new_cost = current_cost + option.cost
            if new_cost + suffix_min_cost[idx + 1] > max_budget + 1e-12:
                continue

            option_conflicts = conflict_map.get(option.name)
            if option_conflicts and not option_conflicts.isdisjoint(chosen_names):
                continue

            reqs = cfg.dependencies.get(option.name, ())
            if any(req not in chosen_names for req in reqs):
                continue

            new_tags = current_tags | set(option.tags)
            if not required_tags.issubset(new_tags | suffix_tags[idx + 1]):
                continue

            path.append(option)
            if cfg.prefix_predicate is not None and not cfg.prefix_predicate(tuple(path)):
                path.pop()
                continue

            added_name = option.name not in chosen_names
            chosen_names.add(option.name)
            solution = backtrack(idx + 1, new_cost, new_tags)
            if solution is not None:
                return solution
            if added_name:
                chosen_names.remove(option.name)
            path.pop()

        return None

    return backtrack(0, 0.0, set())


def beam_search(
    initial_state: S,
    expand_fn: Callable[[S], Iterable[S]],
    score_fn: Callable[[S], float],
    beam_width: int,
    max_depth: int,
    is_goal: Callable[[S], bool],
) -> list[tuple[float, list[S]]]:
    """Ejecuta Beam Search estilo Tree of Thoughts devolviendo los top-k caminos solución."""
    if beam_width <= 0:
        raise ValueError(f"beam_width must be >= 1, got {beam_width!r}.")
    if max_depth < 0:
        raise ValueError(f"max_depth must be >= 0, got {max_depth!r}.")

    init_score = float(score_fn(initial_state))
    if is_goal(initial_state):
        return [(init_score, [initial_state])]

    if max_depth == 0:
        return []

    beam: list[tuple[float, int, list[S]]] = [(init_score, 0, [initial_state])]
    completed: list[tuple[float, int, list[S]]] = []
    order_counter = 1

    for _ in range(max_depth):
        next_active: list[tuple[float, int, list[S]]] = []
        for _, _, path in beam:
            current_state = path[-1]
            for child in expand_fn(current_state):
                child_score = float(score_fn(child))
                child_path = [*path, child]
                entry = (child_score, order_counter, child_path)
                order_counter += 1
                if is_goal(child):
                    completed.append(entry)
                else:
                    next_active.append(entry)

        if not next_active:
            break
        next_active.sort(key=lambda item: (-item[0], item[1]))
        beam = next_active[:beam_width]

    completed.sort(key=lambda item: (-item[0], item[1]))
    return [(score, path) for score, _, path in completed[:beam_width]]
