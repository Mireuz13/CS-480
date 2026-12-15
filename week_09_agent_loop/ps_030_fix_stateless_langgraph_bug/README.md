# #30 — Fix a LangGraph That Forgets Everything *(Modo Debug)*

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Modo:** `debug` | **Stack:** `langgraph` | **Dificultad:** `hard`
- **Cápsula asociada:** [`session_04_sdk_and_langgraph_state`](../lectures/session_04_sdk_and_langgraph_state/slides_and_whiteboard.md)

## Diagnóstico del Bug Silencioso
El bot conversacional en [`starter.py`](./starter.py) responde normalmente al primer mensaje y **no lanza excepciones**, pero sufre **amnesia total en sesiones multi-turno** por dos errores clásicos en grafos de estado:
1. **Sobrescritura destructiva del historial (`messages` sin reducer acumulativo):** `_apply_state_delta` reemplaza `state["messages"] = delta["messages"]` en lugar de acumular mediante un reducer `add_messages` (eliminando incluso el mensaje de entrada del mismo turno).
2. **Ignorar el `checkpointer` por `thread_id`:** Cada llamada `invoke(user_text, thread_id=...)` parte de un estado vacío en blanco en vez de cargar el checkpoint previo del `thread_id` correspondiente y persistir el estado actualizado (además sin aislar correctamente un `thread_id` de otro).

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/ps_030_fix_stateless_langgraph_bug/test_solution.py -v
```
