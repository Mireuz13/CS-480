"""Suite determinista pytest para alg_06: Ordenamiento Topológico y Ejecución Paralela en DAGs.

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
topological_sort_kahn = mod.topological_sort_kahn
parallel_execution_waves = mod.parallel_execution_waves


def test_topological_sort_kahn_lexicographical_tie_break() -> None:
    # Tanto "a" como "b" inician con in_degree=0; al procesar "a" se desbloquea "aa",
    # que es lexicográficamente menor que "b", por lo que el min-heap emite "aa" antes que "b".
    graph = {
        "b": ["d"],
        "a": ["aa"],
        "aa": ["d"],
        "d": [],
    }
    assert topological_sort_kahn(graph) == ["a", "aa", "b", "d"]


def test_topological_sort_kahn_handles_implicit_sink_nodes() -> None:
    graph = {
        "ingest": ["chunk", "embed"],
        "chunk": ["index"],
        "embed": ["index"],
    }
    order = topological_sort_kahn(graph)
    assert order == ["ingest", "chunk", "embed", "index"]


def test_topological_sort_kahn_empty_and_disconnected_dag() -> None:
    assert topological_sort_kahn({}) == []
    graph = {"z": ["a"], "m": []}
    assert topological_sort_kahn(graph) == ["m", "z", "a"]


@pytest.mark.parametrize(
    "cyclic_graph",
    [
        {"a": ["a"]},
        {"a": ["b"], "b": ["a"]},
        {"init": ["step_1"], "step_1": ["step_2"], "step_2": ["step_1"]},
        {"ok_1": ["ok_2"], "c1": ["c2"], "c2": ["c1"]},
    ],
)
def test_topological_sort_kahn_cycle_raises_value_error(cyclic_graph: dict[str, list[str]]) -> None:
    with pytest.raises(ValueError):
        topological_sort_kahn(cyclic_graph)


def test_parallel_execution_waves_fan_out_fan_in() -> None:
    dependencies = {
        "fetch_user": [],
        "fetch_docs": [],
        "rerank": ["fetch_docs"],
        "summarize": ["fetch_docs", "fetch_user"],
        "final_reply": ["rerank", "summarize"],
    }
    assert parallel_execution_waves(dependencies) == [
        ["fetch_docs", "fetch_user"],
        ["rerank", "summarize"],
        ["final_reply"],
    ]


def test_parallel_execution_waves_implicit_root_and_duplicate_deps() -> None:
    # "auth" no aparece como clave explícita y "fetch" está repetido en "parse".
    dependencies = {
        "fetch": ["auth"],
        "parse": ["fetch", "fetch"],
        "store": ["parse", "auth"],
    }
    assert parallel_execution_waves(dependencies) == [
        ["auth"],
        ["fetch"],
        ["parse"],
        ["store"],
    ]


def test_parallel_execution_waves_empty_and_independent_tasks() -> None:
    assert parallel_execution_waves({}) == []
    assert parallel_execution_waves({"t3": [], "t1": [], "t2": []}) == [["t1", "t2", "t3"]]


@pytest.mark.parametrize(
    "cyclic_deps",
    [
        {"a": ["a"]},
        {"a": ["b"], "b": ["a"]},
        {"root": [], "mid": ["root", "end"], "end": ["mid"]},
    ],
)
def test_parallel_execution_waves_cycle_raises_value_error(cyclic_deps: dict[str, list[str]]) -> None:
    with pytest.raises(ValueError):
        parallel_execution_waves(cyclic_deps)
