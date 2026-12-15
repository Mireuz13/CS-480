"""alg_05: Recorridos BFS/DFS y Detección de Ciclos (alg_05_bfs_dfs_and_cycle_detection).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `shortest_path_bfs`, `has_cycle_dfs` y `find_cycle` sobre grafos dirigidos.

Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_05_bfs_dfs_and_cycle_detection/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from enum import IntEnum


class NodeState(IntEnum):
    """Estados de coloración para DFS de 3 estados en grafos dirigidos."""

    UNVISITED = 0
    VISITING = 1
    VISITED = 2


def shortest_path_bfs(
    graph: Mapping[str, Sequence[str]],
    start: str,
    goal: str,
) -> list[str] | None:
    """Encuentra el camino dirigido con menor número de saltos de `start` a `goal` usando BFS.

    Args:
        graph: Lista de adyacencia dirigida `u -> [v1, v2, ...]`.
        start: Nodo de origen.
        goal: Nodo destino.

    Returns:
        Lista `[start, ..., goal]` con el camino más corto, o `None` si `start`/`goal`
        no existen en el grafo o no existe ruta dirigida hacia `goal`.
    """
    raise NotImplementedError("TODO: Implementa shortest_path_bfs en starter.py")


def has_cycle_dfs(graph: Mapping[str, Sequence[str]]) -> bool:
    """Retorna `True` si `graph` contiene al menos un ciclo dirigido (DFS de 3 estados).

    Debe manejar auto-lazos, componentes desconectadas y NO confundir un DAG en diamante
    (nodos `VISITED`) con un ciclo (nodos `VISITING`).
    """
    raise NotImplementedError("TODO: Implementa has_cycle_dfs en starter.py")


def find_cycle(graph: Mapping[str, Sequence[str]]) -> list[str] | None:
    """Retorna un ciclo dirigido `[v_0, ..., v_0]` si existe, o `None` si es un DAG.

    El ciclo retornado debe comenzar y terminar en el mismo nodo y contener
    únicamente los vértices pertenecientes al ciclo (sin el tallo de entrada).
    """
    raise NotImplementedError("TODO: Implementa find_cycle en starter.py")
