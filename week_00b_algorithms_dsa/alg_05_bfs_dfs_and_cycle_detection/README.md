# `alg_05` — Recorridos BFS/DFS y Detección de Ciclos (`alg_05_bfs_dfs_and_cycle_detection`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar **BFS** para hallar el camino más corto en grafos dirigidos sin pesos (`shortest_path_bfs`) y **DFS de 3 estados** (`UNVISITED`, `VISITING`, `VISITED`) para detectar y extraer ciclos (`has_cycle_dfs`, `find_cycle`).

## ¿Qué se rompe en producción sin esto?
Un agente en bucle (`planner -> verifier -> planner -> verifier`) quema el presupuesto completo de tokens en segundos si tu grafo de estados no distingue nodos en la pila activa (`VISITING`) de nodos ya cerrados (`VISITED`). Y si usas solo un conjunto `visited` de 2 estados, un grafo acíclico en diamante (`A -> B -> D`, `A -> C -> D`) produce un falso positivo de ciclo.

```text
  Grafo con tallo + ciclo ("a" -> "b" -> "c" -> "b"):
    Estado durante DFS: [a: VISITING, b: VISITING, c: VISITING] ──▶ ve arista c -> b (VISITING!)
    find_cycle(graph)  ──▶  ["b", "c", "b"]   (NO incluye "a", porque "a" no pertenece al ciclo)

  Diamante DAG ("a" -> ["b","c"], "b" -> ["d"], "c" -> ["d"]):
    Al visitar "c -> d", "d" ya está VISITED (no VISITING) ──▶ has_cycle_dfs = False
```

## Contrato de Funciones (`starter.py`)

El grafo dirigido se representa como `Mapping[str, Sequence[str]]`, donde `graph[u]` lista los vecinos salientes `u -> v` (un nodo puede aparecer solo como vecino sin ser clave explícita). Se provee `NodeState(IntEnum)` con `UNVISITED = 0`, `VISITING = 1`, `VISITED = 2`.

1. `shortest_path_bfs(graph: Mapping[str, Sequence[str]], start: str, goal: str) -> list[str] | None`
   - Usa `collections.deque` y mapa de padres en $O(V + E)$.
   - Si `start` o `goal` no pertenecen al grafo, o no hay camino dirigido de `start` a `goal`, retorna `None`.
   - Si `start == goal` y el nodo existe en el grafo, retorna `[start]`.
   - En cualquier otro caso retorna la lista `[start, ..., goal]` con la mínima cantidad de aristas.

2. `has_cycle_dfs(graph: Mapping[str, Sequence[str]]) -> bool`
   - Recorre todas las componentes (incluso desconectadas) usando DFS de 3 estados (`UNVISITED / VISITING / VISITED`).
   - Retorna `True` si existe algún ciclo dirigido (incluyendo auto-lazos `u -> u`), o `False` si es un DAG.

3. `find_cycle(graph: Mapping[str, Sequence[str]]) -> list[str] | None`
   - Usa el mismo DFS de 3 estados (recorriendo los nodos en orden determinista `sorted(...)`) para retornar el primer ciclo detectado en formato cerrado `[v_0, v_1, ..., v_k, v_0]` (excluyendo cualquier prefijo fuera del ciclo), o `None` si no hay ciclo.

## Casos Borde que tu Código Debe Resistir
- Grafo vacío `{}` -> `shortest_path_bfs` retorna `None`, `has_cycle_dfs` es `False`, `find_cycle` es `None`.
- DAG en forma de diamante (`A -> B -> D`, `A -> C -> D`) -> NO debe reportar falso ciclo.
- Auto-lazo (`{"step": ["step"]}`) -> `has_cycle_dfs` es `True` y `find_cycle` retorna `["step", "step"]`.
- Ciclo en componente desconectada (`{"a": ["b"], "x": ["y"], "y": ["x"]}`) -> detecta `["x", "y", "x"]`.
- Tallo previo al ciclo (`A -> B -> C -> B`) -> `find_cycle` retorna `["B", "C", "B"]`, sin `"A"`.
- Nodos sumidero que aparecen solo como destino (no como clave en `graph`), ej. `{"a": ["b"]}` con `goal="b"`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_05_bfs_dfs_and_cycle_detection/test_solution.py -v
```
