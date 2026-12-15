# `py_07` — Closures, `functools.partial` y Generación de Tool Specs (`py_07_closures_and_partials`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Convertir funciones Python tipadas en descriptores JSON Schema (*Tool Specs*) usando `inspect.signature` y `typing.get_type_hints`, y pre-configurar dependencias con `functools.partial` + *closures* sin perder la introspección de los parámetros restantes.

## ¿Qué se rompe en producción sin esto?
Un agente de producción necesita inyectar secretos (`api_key`, `db_conn`, `tenant_id`) en sus *tools* sin exponérselos al LLM en el esquema JSON. Si usas un `functools.partial` crudo o un wrapper naive:
1. `typing.get_type_hints(partial_obj)` explota con `TypeError` porque `partial` no es una función.
2. Si aplicas `functools.update_wrapper(p, fn)` a secas, `p.__wrapped__` hace que `inspect.signature(p)` vuelva a mostrar `api_key` como parámetro obligatorio del LLM.

```text
  def search_docs(api_key: str, query: str, limit: int = 5) -> list[str]: ...
                        │
   bind_tool_arguments(search_docs, api_key="sk-live")
                        │  (closure + functools.partial + __signature__ actualizada)
                        ▼
   wrapped(query: str, limit: int = 5)   ──►  generate_tool_spec(wrapped)
                                                {
                                                  "name": "search_docs",
                                                  "parameters": {
                                                    "properties": {"query": ..., "limit": ...},
                                                    "required": ["query"]
                                                  }
                                                }
```

## Contrato de Funciones (`starter.py`)

1. `annotation_to_json_schema(annotation: Any) -> dict[str, Any]`
   - Traduce tipos Python a JSON Schema:
     - `str` -> `{"type": "string"}`
     - `int` -> `{"type": "integer"}`
     - `float` -> `{"type": "number"}`
     - `bool` -> `{"type": "boolean"}` (evaluado antes que `int`, ya que `bool` hereda de `int`).
     - `list`, `list[T]` o `Sequence[T]` -> `{"type": "array"}` (con `"items"` cuando `T` está tipado y no es `Any`).
     - `dict`, `dict[K, V]` o `Mapping[K, V]` -> `{"type": "object"}`.
     - `T | None` / `Optional[T]` -> desenvuelve `NoneType` y convierte `T`.
   - Lanza `TypeError` si falta anotación (`inspect.Parameter.empty`) o el tipo no es soportado.

2. `bind_tool_arguments(func: Callable[..., R], /, *fixed_args: Any, **fixed_kwargs: Any) -> Callable[..., R]`
   - Valida tempranamente los argumentos ligados con `inspect.signature(func).bind_partial(...)`.
   - Envuelve `functools.partial(func, *fixed_args, **fixed_kwargs)` en un *closure* que conserva `__name__`, `__doc__`, las anotaciones resueltas de los parámetros restantes y un `__signature__` limpio solo con los parámetros no ligados.
   - Permite llamar al *wrapper* tanto posicionalmente como por keyword con los parámetros restantes (incluso si se ligó un parámetro inicial por keyword), y soporta encadenamiento.

3. `generate_tool_spec(func: Callable[..., Any], *, name: str | None = None, description: str | None = None) -> dict[str, Any]`
   - Soporta funciones normales, *wrappers* creados por `bind_tool_arguments` y objetos `functools.partial` crudos.
   - Retorna `{"name": str, "description": str, "parameters": {"type": "object", "properties": {...}, "required": [...]}}`.
   - Coloca `"default": valor` en `properties[param]` cuando el parámetro tiene valor por defecto, o lo agrega a `"required"` en caso contrario.
   - Lanza `ValueError` si la función acepta `*args` o `**kwargs`.

4. `make_tool_router(tools: Iterable[Callable[..., Any]]) -> Callable[[str, dict[str, Any] | None], Any]`
   - Construye un *closure* despachador indexado por `spec["name"]` (lanza `ValueError` ante nombres duplicados).
   - Al invocar `dispatch(name, arguments)`: lanza `KeyError` si la herramienta no existe, `ValueError` si faltan parámetros requeridos o hay argumentos inesperados, y ejecuta la herramienta devolviendo su resultado.

## Casos Borde que tu Código Debe Resistir
- Módulos con `from __future__ import annotations` donde las anotaciones son *strings* diferidos que deben resolverse con `typing.get_type_hints`.
- `bool` vs `int` (`isinstance(True, int)` es `True`, cuidado con el orden de verificación).
- Pre-ligado por keyword de un parámetro inicial (`bind_tool_arguments(fn, api_key="x")`) seguido de llamada posicional `wrapped("consulta")`.
- Objetos `functools.partial` crudos pasados directamente a `generate_tool_spec`, omitiendo tanto argumentos posicionales como `keywords` pre-ligados.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_07_closures_and_partials/test_solution.py -v
```
