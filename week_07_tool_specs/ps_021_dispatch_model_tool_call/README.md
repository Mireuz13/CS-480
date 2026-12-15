# #21 — Dispatch a Model's Tool Call

- **Semana:** `week_07_tool_specs` (Semana 7: Tool Specs, Validación y Routing)
- **Modo:** `implement` | **Stack:** `agent` | **Dificultad:** `easy`
- **Cápsula asociada:** [`session_01_tool_dispatch_reflection`](../lectures/session_01_tool_dispatch_reflection/slides_and_whiteboard.md)

## Objetivo
Implementar un **dispatcher seguro basado en registro explícito (`ToolRegistry`)** que procese un `ToolCall` emitido por un LLM sin usar jamás `globals()`, capture argumentos JSON malformados o no-objeto, invoque el handler autorizado y devuelva siempre un `ToolResult` serializable ligado al `tool_call_id` exacto (convirtiendo fallos de negocio esperables en observaciones recuperables).

## Ejecución de pruebas
```bash
uv run pytest week_07_tool_specs/ps_021_dispatch_model_tool_call/test_solution.py -v
```
