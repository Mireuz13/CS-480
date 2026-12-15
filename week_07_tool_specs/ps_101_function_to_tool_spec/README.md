# #101 — Turn a Function Into a Tool Spec *(Reflection -> JSON Schema)*

- **Semana:** `week_07_tool_specs` (Semana 7: Tool Specs, Validación y Routing)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_tool_dispatch_reflection`](../lectures/session_01_tool_dispatch_reflection/slides_and_whiteboard.md)

## Objetivo
Generar automáticamente un **JSON Schema estricto compatible con APIs de *tool calling*** a partir de la firma tipada (`inspect.signature` + `typing.get_type_hints` soportando `from __future__ import annotations`) y el docstring de cualquier función Python:
- Mapear `bool -> "boolean"` antes de `int -> "integer"`, `float -> "number"`, `str -> "string"`, `Literal[...] -> enum`, `list[T] -> array`, `dict[str, T] -> object` y uniones `T | None` / `Optional[T]`.
- Incluir en `required` **solo** parámetros sin valor por defecto y fijar `"additionalProperties": False` para impedir claves alucinadas.
- Rechazar funciones con `*args` o `**kwargs` sin contrato tipado o parámetros sin anotación de tipo.

## Ejecución de pruebas
```bash
uv run pytest week_07_tool_specs/ps_101_function_to_tool_spec/test_solution.py -v
```
