# #57 — Ask Before You Delete *(Human-in-the-Loop Gate)*

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Modo:** `agent loop` | **Stack:** `agent` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_02_budgets_human_in_the_loop`](../lectures/session_02_budgets_human_in_the_loop/slides_and_whiteboard.md)

## Objetivo
Construir un **bucle agéntico con puerta obligatoria Human-in-the-Loop (HITL)** antes de ejecutar cualquier herramienta destructiva (`delete_file`, `drop_table`, `purge_records`):
- Herramientas de solo lectura (`requires_approval=False`) se ejecutan automáticamente.
- Toda herramienta destructiva solicita aprobación al `ApprovalCallbackProtocol` enviando el nombre **y el hash canónico de los argumentos exactos**; si un aprobador pre-aprobó `tmp/a.log`, el sistema **impide reutilizar esa aprobación** para `prod/db.sqlite`.
- Si el humano deniega, **no** se ejecuta la mutación y el agente recibe una observación clara `"rejected_by_human"` para informar o corregir el plan.

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/ps_057_human_approval_before_delete/test_solution.py -v
```
