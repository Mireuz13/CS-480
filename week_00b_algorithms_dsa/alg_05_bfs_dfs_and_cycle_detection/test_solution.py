"""Suite determinista pytest para alg_05: Recorridos BFS/DFS y Detección de Ciclos.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType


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
shortest_path_bfs = mod.shortest_path_bfs
has_cycle_dfs = mod.has_cycle_dfs
find_cycle = mod.find_cycle


def test_shortest_path_bfs_picks_minimum_hop_route() -> None:
    graph = {
        "start": ["a", "shortcut"],
        "a": ["b"],
        "b": ["goal"],
        "shortcut": ["goal"],
    }
    assert shortest_path_bfs(graph, "start", "goal") == ["start", "shortcut", "goal"]


def test_shortest_path_bfs_handles_cycles_without_infinite_loop() -> None:
    graph = {
        "plan": ["search", "verify"],
        "search": ["plan", "synthesize"],
        "verify": ["plan"],
        "synthesize": ["done"],
    }
    assert shortest_path_bfs(graph, "plan", "done") == ["plan", "search", "synthesize", "done"]


def test_shortest_path_bfs_same_node_missing_and_unreachable() -> None:
    graph = {"a": ["b"], "c": ["d"]}
    assert shortest_path_bfs(graph, "b", "b") == ["b"]
    assert shortest_path_bfs(graph, "a", "d") is None
    assert shortest_path_bfs(graph, "missing", "b") is None
    assert shortest_path_bfs({}, "a", "a") is None


def test_diamond_dag_is_not_flagged_as_cycle() -> None:
    # Caso crítico: un DFS de 2 estados fallaría confundiendo "d" (VISITED) con ciclo.
    diamond = {
        "a": ["b", "c"],
        "b": ["d"],
        "c": ["d"],
        "d": [],
    }
    assert has_cycle_dfs(diamond) is False
    assert find_cycle(diamond) is None


def test_self_loop_detection() -> None:
    graph = {"init": ["retry"], "retry": ["retry"]}
    assert has_cycle_dfs(graph) is True
    assert find_cycle(graph) == ["retry", "retry"]


def test_disconnected_component_with_cycle() -> None:
    graph = {
        "a": ["b"],
        "b": ["c"],
        "x": ["y"],
        "y": ["z"],
        "z": ["x"],
    }
    assert has_cycle_dfs(graph) is True
    cycle = find_cycle(graph)
    assert cycle is not None
    assert cycle[0] == cycle[-1]
    assert set(cycle[:-1]) == {"x", "y", "z"}
    for u, v in zip(cycle, cycle[1:], strict=False):
        assert v in graph[u]


def test_find_cycle_excludes_entry_stem_prefix() -> None:
    graph = {
        "entry": ["step_1"],
        "step_1": ["step_2"],
        "step_2": ["step_3"],
        "step_3": ["step_1"],
    }
    assert has_cycle_dfs(graph) is True
    cycle = find_cycle(graph)
    assert cycle == ["step_1", "step_2", "step_3", "step_1"]


def test_empty_and_acyclic_disconnected_graphs() -> None:
    assert has_cycle_dfs({}) is False
    assert find_cycle({}) is None

    acyclic = {"n1": ["n2"], "n3": ["n4"]}
    assert has_cycle_dfs(acyclic) is False
    assert find_cycle(acyclic) is None
