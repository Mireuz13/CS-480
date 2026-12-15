# #54 — Keep the File Tools Inside the Workspace

- **Semana:** `week_08_tool_execution` (Semana 8: Concurrencia, Idempotencia y Workspace)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `easy`
- **Cápsula asociada:** [`session_01_workspace_confinement`](../lectures/session_01_workspace_confinement/slides_and_whiteboard.md)

## Objetivo
Confinar estrictamente todas las herramientas de lectura, escritura y listado de archivos dentro de `workspace_root`:
- Usar `.resolve()` e `.is_relative_to(workspace_root.resolve())` para derrotar tanto `..` traversal como **enlaces simbólicos** (*symlinks*) que apuntan fuera de la jaula y ataques por **prefijo hermano** (`/tmp/ws_secret` frente a `/tmp/ws`).
- Rechazar bytes nulos (`\x00`), rutas vacías, rutas absolutas externas y escrituras destructivas sobre el propio directorio raíz.

## Ejecución de pruebas
```bash
uv run pytest week_08_tool_execution/ps_054_confine_file_tools_to_workspace/test_solution.py -v
```
