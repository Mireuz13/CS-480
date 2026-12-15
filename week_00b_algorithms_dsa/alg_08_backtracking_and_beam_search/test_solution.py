"""Suite determinista pytest para alg_08: Backtracking con Poda y Beam Search.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
PlanStep = mod.PlanStep
PlanConstraints = mod.PlanConstraints
solve_constrained_plan = mod.solve_constrained_plan
beam_search = mod.beam_search


def test_constrained_plan_respects_budget_dependencies_conflicts_and_tags() -> None:
    steps = [
        [PlanStep("fast_embed", 2.0, ("embed",)), PlanStep("heavy_embed", 5.0, ("embed",))],
        [PlanStep("bm25", 3.0, ("lexical",)), PlanStep("vector_db", 4.0, ("dense",))],
        [PlanStep("synth_basic", 2.0, ("answer",)), PlanStep("synth_verified", 3.5, ("answer", "cited"))],
    ]
    constraints = PlanConstraints(
        required_tags=("embed", "dense", "cited"),
        forbidden_pairs=(("fast_embed", "vector_db"),),
        dependencies={"synth_verified": ("vector_db",)},
    )
    # fast_embed + vector_db está prohibido; heavy_embed (5) + vector_db (4) + synth_verified (3.5) = 12.5
    assert solve_constrained_plan(steps, max_budget=12.0, constraints=constraints) is None

    plan = solve_constrained_plan(steps, max_budget=13.0, constraints=constraints)
    assert plan is not None
    assert [s.name for s in plan] == ["heavy_embed", "vector_db", "synth_verified"]
    assert sum(s.cost for s in plan) == pytest.approx(12.5)


def test_constrained_plan_early_pruning_avoids_exponential_blowup() -> None:
    # 12 etapas x 3 opciones = 531,441 hojas posibles.
    # Las dos primeras opciones de la etapa 0 se bloquean temprano por predicado/presupuesto.
    calls = 0

    def spy_predicate(prefix: tuple[object, ...]) -> bool:
        nonlocal calls
        calls += 1
        return bool(getattr(prefix[0], "name", None) != "bad_start")

    steps = [[PlanStep("bad_start", 1.0), PlanStep("too_pricey", 50.0), PlanStep("good_start", 1.0)]]
    for stage_idx in range(1, 12):
        steps.append(
            [
                PlanStep(f"s{stage_idx}_a", 1.0),
                PlanStep(f"s{stage_idx}_b", 2.0),
                PlanStep(f"s{stage_idx}_c", 3.0),
            ]
        )

    constraints = PlanConstraints(prefix_predicate=spy_predicate)
    plan = solve_constrained_plan(steps, max_budget=15.0, constraints=constraints)
    assert plan is not None
    assert plan[0].name == "good_start"
    assert len(plan) == 12
    # Con poda temprana, bad_start falla en profundidad 0 y too_pricey ni entra al predicado.
    assert calls <= 20


def test_constrained_plan_required_tags_suffix_pruning() -> None:
    calls = 0

    def spy_predicate(prefix: tuple[object, ...]) -> bool:
        nonlocal calls
        calls += 1
        return True

    steps = [
        [PlanStep("no_tag_a", 1.0), PlanStep("has_alpha", 1.0, ("alpha",))],
        *[
            [PlanStep(f"mid_{i}_1", 1.0), PlanStep(f"mid_{i}_2", 1.0)]
            for i in range(10)
        ],
    ]
    constraints = PlanConstraints(required_tags=("alpha",), prefix_predicate=spy_predicate)
    plan = solve_constrained_plan(steps, max_budget=20.0, constraints=constraints)
    assert plan is not None
    assert plan[0].name == "has_alpha"
    assert calls <= 15


def test_constrained_plan_edge_cases_and_validation() -> None:
    assert solve_constrained_plan([], max_budget=5.0) == []
    assert solve_constrained_plan([], max_budget=5.0, constraints=PlanConstraints(required_tags=("x",))) is None
    assert solve_constrained_plan([[]], max_budget=5.0) is None

    with pytest.raises(ValueError):
        solve_constrained_plan([[PlanStep("a", 1.0)]], max_budget=-1.0)
    with pytest.raises(ValueError):
        solve_constrained_plan([[PlanStep("a", -0.5)]], max_budget=5.0)


def test_beam_search_finds_top_k_goal_paths_in_tree_of_thoughts() -> None:
    # Estado como diccionario no comparable ni hasheable: {"node": str, "score": float}
    tree: dict[str, list[tuple[str, float, bool]]] = {
        "root": [("a", 0.9, False), ("b", 0.8, False), ("c", 0.2, False)],
        "a": [("a1", 0.95, True), ("a2", 0.60, True)],
        "b": [("b1", 0.85, True), ("b2", 0.40, False)],
        "c": [("c1", 0.99, True)],  # Podado en profundidad 1 con beam_width=2!
    }
    scores: dict[str, float] = {"root": 0.0}
    goals: set[str] = set()
    for children in tree.values():
        for name, sc, is_g in children:
            scores[name] = sc
            if is_g:
                goals.add(name)

    def expand(state: dict[str, str]) -> list[dict[str, str]]:
        return [{"node": child} for child, _, _ in tree.get(state["node"], [])]

    results = beam_search(
        initial_state={"node": "root"},
        expand_fn=expand,
        score_fn=lambda st: scores[st["node"]],
        beam_width=2,
        max_depth=3,
        is_goal=lambda st: st["node"] in goals,
    )
    assert len(results) == 2
    assert results[0][0] == pytest.approx(0.95)
    assert [s["node"] for s in results[0][1]] == ["root", "a", "a1"]
    assert results[1][0] == pytest.approx(0.85)
    assert [s["node"] for s in results[1][1]] == ["root", "b", "b1"]


def test_beam_search_prunes_low_scoring_branch_when_beam_width_is_one() -> None:
    # Con beam_width=1 (greedy), elige "fast" (0.9) y pierde la solución en "slow" (0.5 -> 1.0).
    # Con beam_width=2, conserva ambas ramas y encuentra "slow_goal".
    transitions = {
        "S": ["fast", "slow"],
        "fast": ["fast_dead"],
        "slow": ["slow_goal"],
    }
    score_map = {"S": 0.0, "fast": 0.9, "slow": 0.5, "fast_dead": 0.1, "slow_goal": 1.0}

    res_w1 = beam_search(
        "S",
        lambda s: transitions.get(s, []),
        score_map.__getitem__,
        beam_width=1,
        max_depth=2,
        is_goal=lambda s: s == "slow_goal",
    )
    res_w2 = beam_search(
        "S",
        lambda s: transitions.get(s, []),
        score_map.__getitem__,
        beam_width=2,
        max_depth=2,
        is_goal=lambda s: s == "slow_goal",
    )
    assert res_w1 == []
    assert res_w2 == [(1.0, ["S", "slow", "slow_goal"])]


def test_beam_search_initial_goal_and_zero_depth_edge_cases() -> None:
    assert beam_search(
        "done",
        lambda _: ["next"],
        lambda _: 4.2,
        beam_width=2,
        max_depth=0,
        is_goal=lambda s: s == "done",
    ) == [(4.2, ["done"])]

    assert beam_search(
        "start",
        lambda _: ["goal"],
        lambda _: 1.0,
        beam_width=2,
        max_depth=0,
        is_goal=lambda s: s == "goal",
    ) == []


@pytest.mark.parametrize(("width", "depth"), [(0, 2), (-1, 2), (2, -1)])
def test_beam_search_invalid_bounds_raise_value_error(width: int, depth: int) -> None:
    with pytest.raises(ValueError):
        beam_search("s", lambda _: [], lambda _: 0.0, width, depth, lambda _: False)
