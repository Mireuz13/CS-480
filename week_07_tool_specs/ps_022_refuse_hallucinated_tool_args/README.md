# #22 — Refuse the Arguments a Model Invented

- **Semana:** `week_07_tool_specs` (Semana 7: Tool Specs, Validación y Routing)
- **Modo:** `implement` | **Stack:** `agent` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_02_argument_validation_routing`](../lectures/session_02_argument_validation_routing/slides_and_whiteboard.md)

## Objetivo
Implementar una **aduana estricta de validación de argumentos (`validate_tool_arguments`)** antes de invocar cualquier herramienta:
- Prohibir claves extra alucinadas (`additionalProperties=False` $\rightarrow$ bloquear typos como `"reazon"` o `"curreny"` sin descartar en silencio).
- Rechazar suplantación de tipo (`bool` haciéndose pasar por `int`, strings `"7"` para `integer`, `NaN`/`Inf` para números).
- Rechazar strings en blanco en campos obligatorios (`min_length=1`), enums inválidos y valores numéricos fuera de `[minimum, maximum]`.

## Ejecución de pruebas
```bash
uv run pytest week_07_tool_specs/ps_022_refuse_hallucinated_tool_args/test_solution.py -v
```
