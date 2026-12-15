# #48 — Run Tools In Parallel, With Timeouts

- **Semana:** `week_08_tool_execution` (Semana 8: Concurrencia, Idempotencia y Workspace)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_02_parallel_execution_timeouts`](../lectures/session_02_parallel_execution_timeouts/slides_and_whiteboard.md)

## Objetivo
Ejecutar un lote de herramientas asíncronas en paralelo mediante `asyncio`:
1. Aplicar **timeout individual por herramienta (`asyncio.wait_for`)** sin abortar las demás llamadas del lote.
2. Acotar la concurrencia simultánea con **`asyncio.Semaphore(max_concurrency)`**.
3. Devolver **exactamente $N$ resultados en el mismo orden original** de las $N$ peticiones entrantes, aislando fallos (`status="ok"`, `"timeout"`, `"error"`) por `call_id` y propagando cancelaciones externas inesperadas sin tragárselas.

## Ejecución de pruebas
```bash
uv run pytest week_08_tool_execution/ps_048_parallel_tools_with_timeouts/test_solution.py -v
```
