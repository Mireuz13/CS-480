# PS-114 · Work a Ralph Loop Through Its Plan File (`ralph_loop_plan_file_driver`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
En migraciones grandes, el plan vive en disco como checklist Markdown (`PLAN.md`). Un driver confiable lee el archivo, toma **un único ítem abierto** (`- [ ]`), corre un intento aislado, exige verificación objetiva antes de editar `[ ] -> [x]`, y preserva intactas las notas, encabezados y bloques de código del archivo.

## Contrato Técnico
Implementa en `starter.py`:
1. `parse_plan_tasks(plan_markdown: str) -> list[PlanTask]`:
   Parsea ítems `- [ ] <texto>` y `- [x]` / `- [X] <texto>` con su `line_number`, `indent`, `text` y `completed`, ignorando líneas dentro de bloques fenced ```` ``` ````.
2. `mark_task_completed_in_markdown(plan_markdown: str, task: PlanTask) -> str`:
   Reemplaza únicamente `[ ]` por `[x]` en la línea `task.line_number` preservando todo el resto del documento byte a byte.
3. `drive_plan_file(plan_path, worker, verifier, *, max_iterations=20, max_attempts_per_task=3) -> PlanDriverResult`:
   - Lee `plan_path` fresco en cada paso y selecciona la primera tarea con `completed=False`.
   - Ejecuta `worker(task, last_error)` y luego `verifier(task)`.
   - Solo persiste `- [x]` en `plan_path` si `verifier(task).passed` es `True`.
   - Si una tarea falla `max_attempts_per_task` veces consecutivas, detiene con `status="blocked"`.
   - Cuando todas quedan `[x]`, retorna `status="completed"`.
