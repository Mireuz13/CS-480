# #116 — Return a Search Reply That Fits the Context

- **Semana:** `week_08_tool_execution` (Semana 8: Concurrencia, Idempotencia y Workspace)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_output_budget_tree_diff`](../lectures/session_04_output_budget_tree_diff/slides_and_whiteboard.md)

## Objetivo
Construir un **formateador de salida de búsqueda acotada (`format_bounded_search_output`)** que nunca desborde la ventana de contexto del modelo:
- Aplicar el **invariante duro `len(rendered) <= max_chars`** en todo momento (incluso contemplando el pie informativo de omisión dentro de `max_chars` y líneas individuales sobredimensionadas).
- Repartir coincidencias mediante **round-robin por `file_path`** (priorizando primero archivos de mayor relevancia) para que 200 matches de `bundle.min.js` no oculten 1 match clave en `auth.py`.
- Emitir pie explícito indicando cuántas coincidencias y archivos quedaron omitidos cuando haya truncamiento.

## Ejecución de pruebas
```bash
uv run pytest week_08_tool_execution/ps_116_truncate_search_tool_output/test_solution.py -v
```
