"""alg_07: Enrutamiento Óptimo con Dijkstra y A* (alg_07_dijkstra_and_astar).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `dijkstra_min_cost` y `astar_route` respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_07_dijkstra_and_astar/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import TypeAlias

Graph: TypeAlias = Mapping[str, Iterable[tuple[str, float]]]
Heuristic: TypeAlias = Callable[[str], float]


def dijkstra_min_cost(
    graph: Graph,
    start: str,
    goal: str,
) -> tuple[float, list[str]] | None:
    """Encuentra la ruta de costo mínimo desde `start` hasta `goal` usando Dijkstra.

    Reglas:
    - Todas las aristas deben tener costos finitos no negativos (`>= 0`); si existe
      cualquier arista negativa o no finita en `graph`, lanza `ValueError`.
    - Un nodo destino puede existir solo como vecino aunque no sea clave en `graph`.
    - Si `start` o `goal` no pertenecen al grafo o no son alcanzables, retorna `None`.
    - Si `start == goal` y pertenece al grafo, retorna `(0.0, [start])`.

    Args:
        graph: Grafo dirigido ponderado `nodo -> iterable de (vecino, costo)`.
        start: Nodo inicial de enrutamiento.
        goal: Nodo objetivo.

    Returns:
        Tupla `(total_cost, path)` si existe ruta, o `None` si no es alcanzable.

    Raises:
        ValueError: Si alguna arista tiene peso negativo o no finito.
    """
    raise NotImplementedError("TODO: Implementa dijkstra_min_cost en starter.py")


def astar_route(
    graph: Graph,
    start: str,
    goal: str,
    heuristic: Heuristic,
) -> tuple[float, list[str]] | None:
    """Encuentra la ruta de costo mínimo desde `start` hasta `goal` usando A*.

    Reglas:
    - Utiliza `f(n) = g(n) + heuristic(n)` con validación no negativa del grafo.
    - Si `heuristic(n)` retorna un valor negativo o no finito, lanza `ValueError`.
    - Evalúa `heuristic` únicamente sobre nodos descubiertos (y cachea por nodo) para
      evitar trabajo redundante en ramas podadas.
    - Si `start` o `goal` no pertenecen al grafo o no son alcanzables, retorna `None`.

    Args:
        graph: Grafo dirigido ponderado `nodo -> iterable de (vecino, costo)`.
        start: Nodo inicial.
        goal: Nodo objetivo.
        heuristic: Función `h(nodo) -> float` admisible y no negativa.

    Returns:
        Tupla `(total_cost, path)` si existe ruta, o `None` si no es alcanzable.

    Raises:
        ValueError: Si alguna arista o valor heurístico es negativo o no finito.
    """
    raise NotImplementedError("TODO: Implementa astar_route en starter.py")
