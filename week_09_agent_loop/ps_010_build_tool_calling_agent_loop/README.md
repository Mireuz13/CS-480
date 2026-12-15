# #10 — Build a Tool-Calling Agent Loop

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Modo:** `agent loop` | **Stack:** `agent` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_react_and_tool_loops`](../lectures/session_01_react_and_tool_loops/slides_and_whiteboard.md)

## Objetivo
Construir un **bucle agéntico nativo de *tool calling*** robusto y observable:
1. Mantener el historial conversacional cumpliendo el contrato `assistant(tool_calls)` seguido **1-a-1** por mensajes `tool(tool_call_id=...)` en orden exacto.
2. Capturar herramientas desconocidas, JSON malformado y fallos recuperables del handler convirtiéndolos en observaciones JSON serializadas (sin dejar caer excepciones fuera del bucle).
3. Acotar la ejecución con `max_steps`, devolviendo terminación limpia `"completed"` o `"max_steps_reached"` con su traza completa.

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/ps_010_build_tool_calling_agent_loop/test_solution.py -v
```
