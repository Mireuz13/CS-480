"""alg_06: Ordenamiento Topológico y Ejecución Paralela en DAGs (alg_06_dag_topological_sort).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `topological_sort_kahn` y `parallel_execution_waves` sobre DAGs,
lanzando `ValueError` si se detecta un ciclo.

Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_06_dag_topological_sort/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence


def topological_sort_kahn(graph: Mapping[str, Sequence[str]]) -> list[str]:
    """Retorna un ordenamiento topológico determinista de `graph` usando el algoritmo de Kahn.

    Convención de `graph`:
        `graph[u]` contiene los nodos `v` tales que existe la arista dirigida `u -> v`
        (`u` debe completarse antes que `v`).

    Desempate determinista:
        Cuando hay múltiples nodos con `in_degree == 0`, selecciona siempre el menor
        lexicográficamente (usando `heapq`).

    Raises:
        ValueError: Si el grafo contiene al menos un ciclo.
    """
    raise NotImplementedError("TODO: Implementa topological_sort_kahn en starter.py")


def parallel_execution_waves(dependencies: Mapping[str, Sequence[str]]) -> list[list[str]]:
    """Agrupa las tareas de un DAG en oleadas paralelas usando Kahn por niveles.

    Convención de `dependencies`:
        `dependencies[task]` lista los **prerrequisitos** que deben finalizar antes de `task`.
        Ejemplo: `{"rerank": ["fetch_docs"], "fetch_docs": []}` -> `[["fetch_docs"], ["rerank"]]`.

    Determinismo:
        Cada oleada debe estar ordenada lexicográficamente.

    Raises:
        ValueError: Si existe una dependencia cíclica (incluyendo auto-dependencias).
    """
    raise NotImplementedError("TODO: Implementa parallel_execution_waves en starter.py")
