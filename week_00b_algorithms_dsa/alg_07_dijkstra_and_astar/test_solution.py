"""Suite determinista pytest para alg_07: Enrutamiento Óptimo con Dijkstra y A*.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import math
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
dijkstra_min_cost = mod.dijkstra_min_cost
astar_route = mod.astar_route


def test_dijkstra_finds_cheaper_multi_hop_route_over_expensive_direct_hop() -> None:
    graph = {
        "query": [("fast_llm", 0.1), ("embed", 0.2)],
        "fast_llm": [("answer", 1.5)],
        "embed": [("rerank", 0.3)],
        "rerank": [("answer", 0.4)],
    }
    result = dijkstra_min_cost(graph, "query", "answer")
    assert result is not None
    cost, path = result
    assert cost == pytest.approx(0.9)
    assert path == ["query", "embed", "rerank", "answer"]


def test_astar_with_zero_heuristic_matches_dijkstra() -> None:
    graph = {
        "start": [("tool_a", 2.0), ("tool_b", 5.0)],
        "tool_a": [("tool_c", 2.0), ("goal", 10.0)],
        "tool_b": [("goal", 1.0)],
        "tool_c": [("goal", 1.5)],
    }
    d_res = dijkstra_min_cost(graph, "start", "goal")
    a_res = astar_route(graph, "start", "goal", lambda _: 0.0)
    assert d_res is not None and a_res is not None
    assert d_res[0] == pytest.approx(5.5)
    assert a_res[0] == pytest.approx(d_res[0])
    assert a_res[1] == ["start", "tool_a", "tool_c", "goal"]


def test_astar_guided_heuristic_avoids_expanding_unrelated_decoy_branch() -> None:
    # Rama superior directa hacia goal tiene costo 4; rama inferior tiene muchos nodos baratos
    # cerca del inicio (costo 1 c/u) pero heurística grande que los desprioriza.
    graph = {
        "S": [("good_1", 2.0), ("decoy_1", 1.0)],
        "good_1": [("G", 2.0)],
        "decoy_1": [("decoy_2", 1.0)],
        "decoy_2": [("decoy_3", 1.0)],
        "decoy_3": [("decoy_4", 1.0)],
        "decoy_4": [("G", 10.0)],
    }
    coords = {
        "S": 4.0,
        "good_1": 2.0,
        "G": 0.0,
        "decoy_1": 13.0,
        "decoy_2": 12.0,
        "decoy_3": 11.0,
        "decoy_4": 10.0,
    }
    evaluated: list[str] = []

    def admissible_h(node: str) -> float:
        evaluated.append(node)
        return coords[node]

    res = astar_route(graph, "S", "G", admissible_h)
    assert res == (4.0, ["S", "good_1", "G"])
    assert "decoy_2" not in evaluated
    assert "decoy_3" not in evaluated
    assert "decoy_4" not in evaluated


def test_zero_cost_edges_self_loops_and_parallel_edges() -> None:
    graph = {
        "A": [("A", 0.0), ("B", 5.0), ("B", 0.0)],
        "B": [("C", 0.0)],
        "C": [],
    }
    d_res = dijkstra_min_cost(graph, "A", "C")
    a_res = astar_route(graph, "A", "C", lambda _: 0.0)
    assert d_res == (0.0, ["A", "B", "C"])
    assert a_res == (0.0, ["A", "B", "C"])


def test_start_equals_goal_and_missing_or_unreachable_nodes() -> None:
    graph = {
        "A": [("B", 1.0)],
        "isolated": [],
    }
    assert dijkstra_min_cost(graph, "A", "A") == (0.0, ["A"])
    assert dijkstra_min_cost(graph, "B", "B") == (0.0, ["B"])
    assert astar_route(graph, "B", "B", lambda _: 0.0) == (0.0, ["B"])
    assert dijkstra_min_cost(graph, "A", "isolated") is None
    assert astar_route(graph, "A", "unknown", lambda _: 0.0) is None
    assert dijkstra_min_cost({}, "A", "A") is None


def test_handles_non_consistent_but_admissible_heuristic() -> None:
    # S -> A (1), S -> B (2), A -> C (2), B -> C (2), C -> G (1).
    # Ruta óptima S -> A -> C -> G (costo 4).
    # h(A)=3 (admisible pues d*(A,G)=3), h(B)=1, h(C)=1 -> f(B)=3 < f(A)=4,
    # pero luego C se re-relaja desde A con g=3 < g=4.
    graph = {
        "S": [("A", 1.0), ("B", 2.0)],
        "A": [("C", 2.0)],
        "B": [("C", 2.0)],
        "C": [("G", 1.0)],
    }
    h_map = {"S": 4.0, "A": 3.0, "B": 1.0, "C": 1.0, "G": 0.0}
    res = astar_route(graph, "S", "G", h_map.__getitem__)
    assert res == (4.0, ["S", "A", "C", "G"])


@pytest.mark.parametrize("bad_weight", [-0.01, -5.0, math.nan, math.inf])
def test_negative_or_non_finite_edge_weight_raises_value_error(bad_weight: float) -> None:
    graph = {
        "A": [("B", 1.0)],
        "disconnected": [("other", bad_weight)],
    }
    with pytest.raises(ValueError):
        dijkstra_min_cost(graph, "A", "B")
    with pytest.raises(ValueError):
        astar_route(graph, "A", "B", lambda _: 0.0)


@pytest.mark.parametrize("bad_h", [-1.0, math.nan, math.inf])
def test_negative_or_non_finite_heuristic_raises_value_error(bad_h: float) -> None:
    graph = {"A": [("B", 1.0)]}
    with pytest.raises(ValueError):
        astar_route(graph, "A", "B", lambda _: bad_h)


def test_cycles_do_not_cause_infinite_loop() -> None:
    graph = {
        "n1": [("n2", 1.0)],
        "n2": [("n1", 1.0), ("n3", 2.0)],
        "n3": [("n1", 0.5)],
    }
    assert dijkstra_min_cost(graph, "n1", "n3") == (3.0, ["n1", "n2", "n3"])
    assert dijkstra_min_cost(graph, "n1", "missing") is None
