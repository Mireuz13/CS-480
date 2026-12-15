# #103 — Offer Only the Tools This Request Needs *(Dynamic Toolset Filtering)*

- **Semana:** `week_07_tool_specs` (Semana 7: Tool Specs, Validación y Routing)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_03_tool_description_engineering`](../lectures/session_03_tool_description_engineering/slides_and_whiteboard.md)

## Objetivo
Implementar **filtrado dinámico de toolset bajo RBAC estricto y presupuesto duro de tokens**:
1. **RBAC / Permisos PRIMERO:** filtrar herramientas no permitidas para `user_role` **antes** de calcular relevancia o ranking (una tool privilegiada como `delete_record(admin)` jamás debe entrar al contexto de un rol `readonly`).
2. **Core Pinned Tools:** reservar primero las herramientas autorizadas marcadas `pinned=True` (validando que por sí solas quepan en `token_budget` y `max_tools`).
3. **Presupuesto de Tokens y Relevancia:** rellenar el presupuesto restante con las herramientas autorizadas de mayor puntaje sin exceder `token_budget` ni `max_tools`.

## Ejecución de pruebas
```bash
uv run pytest week_07_tool_specs/ps_103_dynamic_toolset_filtering/test_solution.py -v -m "not live"
```
