"""Solución de referencia para alg_07: Enrutamiento Óptimo con Dijkstra y A*."""
from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Iterable, Mapping
from typing import TypeAlias

Graph: TypeAlias = Mapping[str, Iterable[tuple[str, float]]]
Heuristic: TypeAlias = Callable[[str], float]


def _validate_and_normalize_graph(
    graph: Graph,
) -> tuple[dict[str, list[tuple[str, float]]], set[str]]:
    """Valida costos no negativos finitos y construye adyacencia y conjunto de nodos."""
    adj: dict[str, list[tuple[str, float]]] = {}
    nodes: set[str] = set()

    for src, edges in graph.items():
        nodes.add(src)
        normalized_edges: list[tuple[str, float]] = []
        for dst, raw_weight in edges:
            weight = float(raw_weight)
            if not math.isfinite(weight) or weight < 0.0:
                raise ValueError(
                    f"Edge weight ({src!r} -> {dst!r}: {raw_weight!r}) must be finite and >= 0."
                )
            nodes.add(dst)
            normalized_edges.append((dst, weight))
        adj[src] = normalized_edges

    return adj, nodes


def _reconstruct_path(parents: dict[str, str], start: str, goal: str) -> list[str]:
    """Reconstruye el camino desde `start` hasta `goal` usando el mapa de padres."""
    path: list[str] = [goal]
    current = goal
    while current != start:
        current = parents[current]
        path.append(current)
    path.reverse()
    return path


def _shortest_path(
    graph: Graph,
    start: str,
    goal: str,
    heuristic: Heuristic | None,
) -> tuple[float, list[str]] | None:
    """Núcleo compartido para Dijkstra (`heuristic=None`) y A*."""
    adj, nodes = _validate_and_normalize_graph(graph)
    if start not in nodes or goal not in nodes:
        return None

    h_cache: dict[str, float] = {}

    def eval_h(node: str) -> float:
        if heuristic is None:
            return 0.0
        if node not in h_cache:
            val = float(heuristic(node))
            if not math.isfinite(val) or val < 0.0:
                raise ValueError(
                    f"Heuristic for node {node!r} must be finite and >= 0, got {val!r}."
                )
            h_cache[node] = val
        return h_cache[node]

    start_h = eval_h(start)
    if start == goal:
        return (0.0, [start])

    best_g: dict[str, float] = {start: 0.0}
    parents: dict[str, str] = {}
    # (f_score, h_score, node, g_score): menor h desempata hacia nodos más cercanos a goal.
    heap: list[tuple[float, float, str, float]] = [(start_h, start_h, start, 0.0)]

    while heap:
        _, _, current, current_g = heapq.heappop(heap)
        if current_g > best_g.get(current, math.inf):
            continue
        if current == goal:
            return (current_g, _reconstruct_path(parents, start, goal))

        for neighbor, weight in adj.get(current, ()):
            tentative_g = current_g + weight
            if tentative_g < best_g.get(neighbor, math.inf):
                best_g[neighbor] = tentative_g
                parents[neighbor] = current
                neighbor_h = eval_h(neighbor)
                heapq.heappush(
                    heap,
                    (tentative_g + neighbor_h, neighbor_h, neighbor, tentative_g),
                )

    return None


def dijkstra_min_cost(
    graph: Graph,
    start: str,
    goal: str,
) -> tuple[float, list[str]] | None:
    """Encuentra la ruta de costo mínimo desde `start` hasta `goal` usando Dijkstra."""
    return _shortest_path(graph, start, goal, heuristic=None)


def astar_route(
    graph: Graph,
    start: str,
    goal: str,
    heuristic: Heuristic,
) -> tuple[float, list[str]] | None:
    """Encuentra la ruta de costo mínimo desde `start` hasta `goal` usando A*."""
    return _shortest_path(graph, start, goal, heuristic=heuristic)
