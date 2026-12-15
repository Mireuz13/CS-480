"""Solución de referencia para alg_05: Recorridos BFS/DFS y Detección de Ciclos."""
from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from enum import IntEnum


class NodeState(IntEnum):
    """Estados de coloración para DFS de 3 estados en grafos dirigidos."""

    UNVISITED = 0
    VISITING = 1
    VISITED = 2


def _collect_nodes(graph: Mapping[str, Sequence[str]]) -> set[str]:
    nodes = set(graph.keys())
    for neighbors in graph.values():
        nodes.update(neighbors)
    return nodes


def shortest_path_bfs(
    graph: Mapping[str, Sequence[str]],
    start: str,
    goal: str,
) -> list[str] | None:
    """Encuentra el camino dirigido con menor número de saltos usando BFS en O(V + E)."""
    known_nodes = _collect_nodes(graph)
    if start not in known_nodes or goal not in known_nodes:
        return None
    if start == goal:
        return [start]

    queue: deque[str] = deque([start])
    parent: dict[str, str | None] = {start: None}

    while queue:
        current = queue.popleft()
        for neighbor in graph.get(current, ()):
            if neighbor in parent:
                continue
            parent[neighbor] = current
            if neighbor == goal:
                path: list[str] = []
                cursor: str | None = goal
                while cursor is not None:
                    path.append(cursor)
                    cursor = parent[cursor]
                path.reverse()
                return path
            queue.append(neighbor)

    return None


def find_cycle(graph: Mapping[str, Sequence[str]]) -> list[str] | None:
    """Detecta y extrae un ciclo dirigido `[v_0, ..., v_0]` mediante DFS de 3 estados."""
    all_nodes = sorted(_collect_nodes(graph))
    if not all_nodes:
        return None

    state: dict[str, NodeState] = {node: NodeState.UNVISITED for node in all_nodes}
    path: list[str] = []
    in_path_pos: dict[str, int] = {}

    def _dfs(node: str) -> list[str] | None:
        state[node] = NodeState.VISITING
        in_path_pos[node] = len(path)
        path.append(node)

        for neighbor in graph.get(node, ()):
            nbr_state = state[neighbor]
            if nbr_state == NodeState.VISITING:
                cycle_start = in_path_pos[neighbor]
                return path[cycle_start:] + [neighbor]
            if nbr_state == NodeState.UNVISITED:
                found = _dfs(neighbor)
                if found is not None:
                    return found

        path.pop()
        del in_path_pos[node]
        state[node] = NodeState.VISITED
        return None

    for root in all_nodes:
        if state[root] == NodeState.UNVISITED:
            cycle = _dfs(root)
            if cycle is not None:
                return cycle

    return None


def has_cycle_dfs(graph: Mapping[str, Sequence[str]]) -> bool:
    """Retorna `True` si `graph` contiene al menos un ciclo dirigido."""
    return find_cycle(graph) is not None
