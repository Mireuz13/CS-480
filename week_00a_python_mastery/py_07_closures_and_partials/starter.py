"""py_07: Closures, functools.partial y Generación de Tool Specs (py_07_closures_and_partials).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_07_closures_and_partials/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, TypeVar

R = TypeVar("R")


def annotation_to_json_schema(annotation: Any) -> dict[str, Any]:
    """Convierte una anotación de tipo Python a un esquema JSON Schema básico.

    Mapeo requerido:
    - `str` -> `{"type": "string"}`
    - `bool` -> `{"type": "boolean"}`
    - `int` -> `{"type": "integer"}`
    - `float` -> `{"type": "number"}`
    - `list` / `list[T]` / `Sequence[T]` -> `{"type": "array"}` (con `"items"` si `T` es concreto)
    - `dict` / `dict[K, V]` / `Mapping[K, V]` -> `{"type": "object"}`
    - `T | None` / `Optional[T]` -> esquema de `T`

    Args:
        annotation: Tipo o anotación Python ya resuelta.

    Returns:
        Diccionario compatible con JSON Schema.

    Raises:
        TypeError: Si la anotación está vacía (`inspect.Parameter.empty`) o no está soportada.
    """
    raise NotImplementedError("TODO: Implementa annotation_to_json_schema en starter.py")


def bind_tool_arguments(
    func: Callable[..., R],
    /,
    *fixed_args: Any,
    **fixed_kwargs: Any,
) -> Callable[..., R]:
    """Pre-configura argumentos usando `functools.partial` y un closure sin perder introspección.

    El callable retornado debe:
    - Validar inmediatamente `fixed_args` / `fixed_kwargs` contra la firma de `func`.
    - Exponer `__name__`, `__doc__`, `__signature__` y `__annotations__` solo para
      los parámetros restantes (no ligados).
    - Funcionar con `inspect.signature`, `typing.get_type_hints` y `generate_tool_spec`,
      así como al ser invocado posicionalmente o por keyword con los parámetros restantes.

    Args:
        func: Función original o ya envuelta.
        *fixed_args: Argumentos posicionales fijos a pre-ligar.
        **fixed_kwargs: Argumentos por nombre a pre-ligar.

    Returns:
        Closure tipado con los argumentos pre-configurados.
    """
    raise NotImplementedError("TODO: Implementa bind_tool_arguments en starter.py")


def generate_tool_spec(
    func: Callable[..., Any],
    *,
    name: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Genera un descriptor de Tool Spec JSON Schema a partir de una función tipada.

    Formato retornado:
    ```python
    {
        "name": "<nombre>",
        "description": "<docstring limpio o descripción>",
        "parameters": {
            "type": "object",
            "properties": {
                "<param>": {"type": "...", ...},
            },
            "required": ["<param_sin_default>", ...],
        },
    }
    ```

    Debe soportar funciones con `from __future__ import annotations`, closures generados por
    `bind_tool_arguments` y objetos `functools.partial` crudos.

    Args:
        func: Callable a inspeccionar.
        name: Nombre opcional que sobrescribe `func.__name__`.
        description: Descripción opcional que sobrescribe el docstring.

    Returns:
        Diccionario serializable a JSON con el Tool Spec.

    Raises:
        TypeError: Si falta alguna anotación de parámetro o no es convertible a JSON Schema.
        ValueError: Si la función expone parámetros variádicos (`*args` o `**kwargs`).
    """
    raise NotImplementedError("TODO: Implementa generate_tool_spec en starter.py")


def make_tool_router(
    tools: Iterable[Callable[..., Any]],
) -> Callable[[str, dict[str, Any] | None], Any]:
    """Crea un closure despachador de herramientas validando contra sus Tool Specs.

    El router indexa cada herramienta por su `spec["name"]` (lanza `ValueError` si
    hay nombres duplicados). La función devuelta `dispatch(name, arguments=None)` debe:
    - Lanzar `KeyError` si `name` no está registrado.
    - Validar que no falten parámetros en `required` y no existan llaves desconocidas
      (lanzando `ValueError` en ambos casos).
    - Ejecutar la herramienta y retornar su resultado.

    Args:
        tools: Colección de callables registrables como tools.

    Returns:
        Closure `(name, arguments=None) -> Any`.
    """
    raise NotImplementedError("TODO: Implementa make_tool_router en starter.py")
