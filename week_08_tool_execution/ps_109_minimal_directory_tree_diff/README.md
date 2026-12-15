# #109 — Diff Two Directory Trees Into the Fewest Edits

- **Semana:** `week_08_tool_execution` (Semana 8: Concurrencia, Idempotencia y Workspace)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_output_budget_tree_diff`](../lectures/session_04_output_budget_tree_diff/slides_and_whiteboard.md)

## Objetivo
Calcular el conjunto **mínimo y seguro en orden de ejecución** de operaciones (`delete_file`, `update_file`, `create_file`) necesario para transformar un snapshot de árbol de archivos `before` en `after`:
- **Minimalidad:** Archivos con ruta y contenido idénticos no emiten operación alguna (0 no-ops).
- **Seguridad topológica:** Todas las operaciones `delete_file` (ordenadas por profundidad descendente) se emiten **antes** de cualquier `create_file`/`update_file`, resolviendo automáticamente conflictos archivo $\leftrightarrow$ directorio (ej. `"legacy"` como archivo pasando a `"legacy/run.py"`).

## Ejecución de pruebas
```bash
uv run pytest week_08_tool_execution/ps_109_minimal_directory_tree_diff/test_solution.py -v
```
