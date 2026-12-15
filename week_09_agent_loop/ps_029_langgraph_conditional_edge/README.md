# #29 — Build a LangGraph With a Conditional Edge

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Modo:** `implement` | **Stack:** `langgraph` (máquina de estados tipada determinista) | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_sdk_and_langgraph_state`](../lectures/session_04_sdk_and_langgraph_state/slides_and_whiteboard.md)

## Objetivo
Construir un **motor de grafos de estado con aristas condicionales (`StateGraph`)** fiel a la arquitectura de LangGraph (ejecutable 100% offline sin depender de llamadas externas):
- Registrar nodos, aristas directas y **`add_conditional_edges(source, route_fn, path_map)`**.
- Garantizar la condición de parada en ciclos (`draft -> critique -> draft`) verificando contadores de iteración (`revisions >= max_revisions -> END`) además de un **`recursion_limit`** global contra ciclos infinitos.

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/ps_029_langgraph_conditional_edge/test_solution.py -v
```
