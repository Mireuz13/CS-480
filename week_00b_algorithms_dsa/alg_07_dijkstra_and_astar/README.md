# `alg_07` — Enrutamiento Óptimo con Dijkstra y A* (`alg_07_dijkstra_and_astar`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar `dijkstra_min_cost` y `astar_route` para encontrar rutas de costo mínimo entre nodos de herramientas o modelos en un grafo dirigido con pesos no negativos, devolviendo `(total_cost, path)`.

## ¿Qué se rompe en producción sin esto?
Un router ingenuo basado en BFS cuenta solo saltos (ignorando latencia o costo en dólares por llamada) o usa heurísticas codiciosas sin costo acumulado (`g`), eligiendo cadenas aparentemente prometedoras que terminan siendo mucho más caras; además, aceptar costos negativos sin validar provoca bucles infinitos en colas de prioridad.

```text
  start="query" ──(0.2)──▶ "embed" ──(0.3)──▶ "rerank" ──(0.4)──▶ goal="answer"   (total=0.9)
       │                                                              ▲
       └──────────(0.1)──▶ "fast_llm" ──────────────(1.5)─────────────┘             (total=1.6)

  dijkstra_min_cost(graph, "query", "answer")  ──▶  (0.9, ["query", "embed", "rerank", "answer"])
  astar_route(graph, "query", "answer", h)     ──▶  (0.9, ["query", "embed", "rerank", "answer"])
```

## Contrato de Funciones (`starter.py`)

1. `dijkstra_min_cost(graph: Graph, start: str, goal: str) -> tuple[float, list[str]] | None`
   - `graph` es un mapeo `nodo -> iterable de (vecino, costo)`. Los nodos destino pueden no aparecer como claves de nivel superior si no tienen aristas salientes.
   - Si cualquier arista en `graph` tiene costo `< 0` o no finito (`NaN`/`inf`), lanza `ValueError`.
   - Si `start` o `goal` no existen en el grafo o no hay camino posible, retorna `None`.
   - Si `start == goal` y el nodo pertenece al grafo, retorna `(0.0, [start])`.
   - Retorna `(float(total_cost), path)` con `path[0] == start` y `path[-1] == goal`.

2. `astar_route(graph: Graph, start: str, goal: str, heuristic: Heuristic) -> tuple[float, list[str]] | None`
   - Usa prioridad `f(n) = g(n) + heuristic(n)` (con desempate por menor `h(n)` y orden lexicográfico de nodo) para guiar la búsqueda hacia `goal` sin perder optimalidad cuando `heuristic` es admisible.
   - Valida pesos del grafo igual que Dijkstra y rechaza con `ValueError` si `heuristic(n)` retorna un valor `< 0` o no finito.
   - Evita reevaluar la heurística innecesariamente sobre ramas no exploradas (p. ej. usando caché por nodo al descubrirlo).

## Casos Borde que tu Código Debe Resistir
- Aristas de costo `0.0` (válidas) vs. aristas negativas (`-0.01`, lanzan `ValueError` incluso en componentes no alcanzadas).
- Nodos destino hoja que no figuran como claves en `graph` (`{"A": [("B", 2.0)]}`).
- Aristas paralelas con distinto peso entre los mismos dos nodos y auto-bucles (`A -> A`).
- Heurística nula (`lambda _: 0.0`) coincidiendo exactamente en costo con Dijkstra, y heurística informada que evita expandir ramas engañosas de alto costo.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_07_dijkstra_and_astar/test_solution.py -v
```
