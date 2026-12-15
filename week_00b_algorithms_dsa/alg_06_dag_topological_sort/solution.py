"""Solución de referencia para alg_06: Ordenamiento Topológico y Ejecución Paralela en DAGs."""
from __future__ import annotations

import heapq
from collections.abc import Mapping, Sequence


def topological_sort_kahn(graph: Mapping[str, Sequence[str]]) -> list[str]:
    """Retorna un ordenamiento topológico lexicográficamente determinista usando Kahn + min-heap."""
    all_nodes: set[str] = set(graph.keys())
    for neighbors in graph.values():
        all_nodes.update(neighbors)

    if not all_nodes:
        return []

    in_degree: dict[str, int] = {node: 0 for node in all_nodes}
    for neighbors in graph.values():
        for v in neighbors:
            in_degree[v] += 1

    ready: list[str] = [node for node, deg in in_degree.items() if deg == 0]
    heapq.heapify(ready)

    order: list[str] = []
    while ready:
        u = heapq.heappop(ready)
        order.append(u)
        for v in graph.get(u, ()):
            in_degree[v] -= 1
            if in_degree[v] == 0:
                heapq.heappush(ready, v)

    if len(order) != len(all_nodes):
        raise ValueError("Cycle detected in graph; topological sort requires a DAG.")

    return order


def parallel_execution_waves(dependencies: Mapping[str, Sequence[str]]) -> list[list[str]]:
    """Agrupa subtareas de un DAG en oleadas paralelas ordenadas lexicográficamente."""
    all_tasks: set[str] = set(dependencies.keys())
    for prereqs in dependencies.values():
        all_tasks.update(prereqs)

    if not all_tasks:
        return []

    dependents: dict[str, list[str]] = {task: [] for task in all_tasks}
    in_degree: dict[str, int] = {task: 0 for task in all_tasks}

    for task, prereqs in dependencies.items():
        unique_prereqs = set(prereqs)
        in_degree[task] = len(unique_prereqs)
        for prereq in unique_prereqs:
            dependents[prereq].append(task)

    current_wave = sorted(task for task, deg in in_degree.items() if deg == 0)
    waves: list[list[str]] = []
    processed = 0

    while current_wave:
        waves.append(current_wave)
        processed += len(current_wave)
        next_wave: list[str] = []
        for task in current_wave:
            for dependent in dependents[task]:
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    next_wave.append(dependent)
        current_wave = sorted(next_wave)

    if processed != len(all_tasks):
        raise ValueError("Cycle detected in task dependencies; parallel execution requires a DAG.")

    return waves
