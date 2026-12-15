# #107 — Catch the Tool Call the Model Already Made *(Deduplication)*

- **Semana:** `week_08_tool_execution` (Semana 8: Concurrencia, Idempotencia y Workspace)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_03_idempotency_deduplication`](../lectures/session_03_idempotency_deduplication/slides_and_whiteboard.md)

## Objetivo
Implementar un **deduplicador inteligente de llamadas de herramientas (`ToolCallDeduplicator`)** que distinga herramientas **de solo lectura (`read_only=True`)** de herramientas **mutadoras (`read_only=False`)**:
- Dos llamadas idénticas de lectura dentro de la misma época (`{"a": 1, "b": 2}` vs `{"b": 2, "a": 1}`) devuelven resultado cacheado sin volver a invocar el handler.
- Toda herramienta mutadora (`write_file`, `update_status`, `delete`) **nunca** se salta como *read cache hit*, ejecuta normalmente y **incrementa el `epoch`**, invalidando lecturas cacheadas previas para no servir estado obsoleto.
- Opcionalmente detecta y bloquea reintentos idénticos consecutivos en bucle (`LoopGuard`).

## Ejecución de pruebas
```bash
uv run pytest week_08_tool_execution/ps_107_deduplicate_repeated_tool_calls/test_solution.py -v
```
