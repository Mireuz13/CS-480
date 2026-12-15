"""Suite determinista pytest para alg_12: Multi-Armed Bandits (UCB1) y MCTS Básico.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import math
import os
import random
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
UCB1Bandit = mod.UCB1Bandit
MCTSNode = mod.MCTSNode
mcts_search = mod.mcts_search


def test_ucb1_pulls_every_unvisited_arm_first_in_order() -> None:
    bandit = UCB1Bandit(["model_a", "model_b", "model_c"], c=1.4)
    seen: list[str] = []
    for reward in (0.9, 0.2, 0.5):
        arm = bandit.select_arm()
        seen.append(arm)
        bandit.update(arm, reward)

    assert seen == ["model_a", "model_b", "model_c"]
    assert bandit.total_pulls == 3
    assert bandit.counts == {"model_a": 1, "model_b": 1, "model_c": 1}


def test_ucb1_converges_on_best_arm_and_matches_formula() -> None:
    # Con medias [0.2, 0.8], después de probar cada brazo 1 vez, model_b domina.
    bandit = UCB1Bandit(["slow", "fast"], c=0.5)
    bandit.update("slow", 0.2)
    bandit.update("fast", 0.8)

    # Verifica fórmula exacta en pull 3:
    # slow: 0.2 + 0.5 * sqrt(ln(2)/1) ≈ 0.6163
    # fast: 0.8 + 0.5 * sqrt(ln(2)/1) ≈ 1.2163 -> elige "fast"
    assert bandit.select_arm() == "fast"

    rng = random.Random(42)
    true_probs = {"slow": 0.25, "fast": 0.85}
    for _ in range(100):
        arm = bandit.select_arm()
        reward = 1.0 if rng.random() < true_probs[arm] else 0.0
        bandit.update(arm, reward)

    assert bandit.counts["fast"] > bandit.counts["slow"] * 2
    assert bandit.values["fast"] == pytest.approx(0.85, abs=0.12)


def test_ucb1_zero_exploration_is_pure_greedy_after_warmup() -> None:
    bandit = UCB1Bandit(["a", "b"], c=0.0)
    bandit.update("a", 0.6)
    bandit.update("b", 0.5)
    for _ in range(5):
        assert bandit.select_arm() == "a"
        bandit.update("a", 0.6)


def test_ucb1_validation_errors() -> None:
    with pytest.raises(ValueError):
        UCB1Bandit([])
    with pytest.raises(ValueError):
        UCB1Bandit(["a", "a"])
    with pytest.raises(ValueError):
        UCB1Bandit(["a"], c=-0.1)
    with pytest.raises(ValueError):
        UCB1Bandit(["a"], c=math.nan)

    bandit = UCB1Bandit(["a", "b"])
    with pytest.raises(ValueError):
        bandit.update("missing", 1.0)
    with pytest.raises(ValueError):
        bandit.update("a", math.inf)


def test_mcts_node_uct_score_and_best_child() -> None:
    parent = MCTSNode(state="root", visits=10, total_value=5.0)
    unvisited = MCTSNode(state="u", parent=parent, action="u", visits=0, total_value=0.0)
    visited = MCTSNode(state="v", parent=parent, action="v", visits=4, total_value=3.0)
    parent.children = {"u": unvisited, "v": visited}

    assert parent.mean_value == pytest.approx(0.5)
    assert unvisited.mean_value == pytest.approx(0.0)
    assert math.isinf(unvisited.uct_score())
    expected_v = 0.75 + 1.0 * math.sqrt(math.log(10) / 4)
    assert visited.uct_score(exploration_weight=1.0) == pytest.approx(expected_v)
    assert parent.best_child(exploration_weight=1.0) is unvisited


def test_mcts_search_finds_optimal_branch_with_two_step_tree() -> None:
    # Árbol de 2 niveles:
    # root -> "left"  -> ["l1" (0.2), "l2" (0.3)]
    # root -> "right" -> ["r1" (0.4), "r2" (0.95)]
    transitions: dict[tuple[str, str], str] = {
        ("root", "left"): "left",
        ("root", "right"): "right",
        ("left", "pick_1"): "l1",
        ("left", "pick_2"): "l2",
        ("right", "pick_1"): "r1",
        ("right", "pick_2"): "r2",
    }
    legal = {
        "root": ["left", "right"],
        "left": ["pick_1", "pick_2"],
        "right": ["pick_1", "pick_2"],
    }
    rewards = {"l1": 0.2, "l2": 0.3, "r1": 0.4, "r2": 0.95}

    def rollout(state: str, rng: random.Random) -> float:
        curr = state
        while legal.get(curr):
            act = rng.choice(legal[curr])
            curr = transitions[(curr, act)]
        return rewards[curr] + rng.uniform(-0.02, 0.02)

    best_action, root = mcts_search(
        root_state="root",
        legal_actions_fn=lambda s: legal.get(s, []),
        step_fn=lambda s, a: transitions[(s, a)],
        rollout_fn=rollout,
        iterations=120,
        rng=random.Random(123),
    )

    assert best_action == "right"
    assert root.visits == 120
    assert sum(c.visits for c in root.children.values()) == 120
    assert root.children["right"].visits > root.children["left"].visits


def test_mcts_search_is_deterministic_with_seeded_rng() -> None:
    def legal(state: int) -> list[str]:
        return ["a", "b", "c"] if state == 0 else []

    def step(state: int, action: str) -> int:
        return {"a": 1, "b": 2, "c": 3}[action]

    def rollout(state: int, rng: random.Random) -> float:
        base = {1: 0.3, 2: 0.8, 3: 0.5}[state]
        return base + rng.gauss(0.0, 0.2)

    act1, root1 = mcts_search(0, legal, step, rollout, iterations=60, rng=random.Random(999))
    act2, root2 = mcts_search(0, legal, step, rollout, iterations=60, rng=random.Random(999))

    assert act1 == act2 == "b"
    assert {k: (v.visits, round(v.total_value, 8)) for k, v in root1.children.items()} == {
        k: (v.visits, round(v.total_value, 8)) for k, v in root2.children.items()
    }


def test_mcts_search_handles_shallow_terminal_nodes_and_single_iteration() -> None:
    # Profundidad 1: los hijos son terminales inmediatamente (`legal_actions == []`).
    best_action, root = mcts_search(
        root_state="start",
        legal_actions_fn=lambda s: ["only"] if s == "start" else [],
        step_fn=lambda s, a: f"{s}->{a}",
        rollout_fn=lambda s, _rng: 1.0,
        iterations=10,
        rng=random.Random(1),
    )
    assert best_action == "only"
    assert root.visits == 10
    assert root.children["only"].visits == 10
    assert root.children["only"].mean_value == pytest.approx(1.0)

    one_act, one_root = mcts_search(
        root_state="start",
        legal_actions_fn=lambda s: ["a", "b"] if s == "start" else [],
        step_fn=lambda s, a: a,
        rollout_fn=lambda s, _rng: 0.5,
        iterations=1,
    )
    assert one_act == "a"
    assert one_root.visits == 1


def test_mcts_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        mcts_search("end", lambda _: [], lambda s, a: s, lambda s, r: 0.0, iterations=5)
    with pytest.raises(ValueError):
        mcts_search("s", lambda _: ["a"], lambda s, a: s, lambda s, r: 0.0, iterations=0)
    with pytest.raises(ValueError):
        mcts_search(
            "s",
            lambda _: ["a"],
            lambda s, a: s,
            lambda s, r: 0.0,
            iterations=5,
            exploration_weight=-1.0,
        )
    empty_node = MCTSNode(state="leaf")
    with pytest.raises(ValueError):
        empty_node.best_child()
