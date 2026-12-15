"""Solución de referencia para py_07: Closures, functools.partial y Tool Specs."""
from __future__ import annotations

import functools
import inspect
import types
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, TypeVar, Union, cast, get_args, get_origin, get_type_hints

R = TypeVar("R")


def _unwrap_callable(func: Callable[..., Any]) -> tuple[Callable[..., Any], set[str]]:
    """Obtiene la función base subyacente y los keywords pre-ligados en cadenas `partial`."""
    bound_keywords: set[str] = set()
    current: Any = func
    while isinstance(current, functools.partial):
        if current.keywords:
            bound_keywords.update(current.keywords.keys())
        current = current.func
    return cast(Callable[..., Any], current), bound_keywords


def annotation_to_json_schema(annotation: Any) -> dict[str, Any]:
    """Convierte una anotación de tipo Python a su descriptor JSON Schema."""
    if annotation is inspect.Parameter.empty or annotation is Any:
        raise TypeError(f"Missing or unsupported type annotation for tool parameter: {annotation!r}")

    origin = get_origin(annotation)
    args = get_args(annotation)

    # Desenvolver Optional[T] / T | None
    if origin in (Union, types.UnionType):
        non_none = [arg for arg in args if arg is not type(None)]
        if len(non_none) == 1 and len(non_none) < len(args):
            return annotation_to_json_schema(non_none[0])
        raise TypeError(f"Unsupported multi-type union annotation: {annotation!r}")

    # bool hereda de int en Python; evaluarlo primero evita clasificar bool como integer
    if annotation is bool:
        return {"type": "boolean"}
    if annotation is str:
        return {"type": "string"}
    if annotation is int:
        return {"type": "integer"}
    if annotation is float:
        return {"type": "number"}

    if annotation is list or origin in (list, Sequence):
        schema: dict[str, Any] = {"type": "array"}
        if args and args[0] is not Any:
            schema["items"] = annotation_to_json_schema(args[0])
        return schema

    if annotation is dict or origin in (dict, Mapping):
        return {"type": "object"}

    raise TypeError(f"Unsupported type annotation for JSON Schema: {annotation!r}")


def bind_tool_arguments(
    func: Callable[..., R],
    /,
    *fixed_args: Any,
    **fixed_kwargs: Any,
) -> Callable[..., R]:
    """Envuelve `functools.partial` en un closure conservando introspección de parámetros libres."""
    orig_sig = inspect.signature(func)
    bound_check = orig_sig.bind_partial(*fixed_args, **fixed_kwargs)

    base_func, prior_partial_keywords = _unwrap_callable(func)
    bound_names = set(bound_check.arguments.keys()) | prior_partial_keywords
    resolved_hints = get_type_hints(base_func)

    remaining_params: list[inspect.Parameter] = []
    for param_name, param in orig_sig.parameters.items():
        if param_name in bound_names:
            continue
        resolved_annotation = resolved_hints.get(param_name, param.annotation)
        remaining_params.append(param.replace(annotation=resolved_annotation))

    new_sig = orig_sig.replace(
        parameters=remaining_params,
        return_annotation=resolved_hints.get("return", orig_sig.return_annotation),
    )
    partial_fn = functools.partial(func, *fixed_args, **fixed_kwargs)
    remaining_names = {p.name for p in remaining_params}

    def wrapper(*call_args: Any, **call_kwargs: Any) -> R:
        call_bound = new_sig.bind(*call_args, **call_kwargs)
        pos_args: list[Any] = []
        kw_args: dict[str, Any] = {}
        for param_name, value in call_bound.arguments.items():
            param = new_sig.parameters[param_name]
            if param.kind == inspect.Parameter.POSITIONAL_ONLY:
                pos_args.append(value)
            elif param.kind == inspect.Parameter.VAR_POSITIONAL:
                pos_args.extend(value)
            elif param.kind == inspect.Parameter.VAR_KEYWORD:
                kw_args.update(value)
            else:
                kw_args[param_name] = value
        return cast(R, partial_fn(*pos_args, **kw_args))

    functools.update_wrapper(wrapper, base_func)
    # Asignar __signature__ y __annotations__ después de update_wrapper para evitar que
    # inspect.signature siga __wrapped__ hacia la función original sin filtrar.
    wrapper.__signature__ = new_sig  # type: ignore[attr-defined]
    wrapper.__annotations__ = {
        key: val
        for key, val in resolved_hints.items()
        if key == "return" or key in remaining_names
    }
    return wrapper


def generate_tool_spec(
    func: Callable[..., Any],
    *,
    name: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Construye un descriptor Tool Spec JSON Schema desde la firma y tipos de `func`."""
    base_func, bound_keywords = _unwrap_callable(func)
    sig = inspect.signature(func)
    resolved_hints = get_type_hints(base_func)

    tool_name = name if name is not None else getattr(base_func, "__name__", "<anonymous>")
    if not tool_name:
        raise ValueError("Tool name must not be empty.")

    tool_description = description if description is not None else (inspect.getdoc(base_func) or "")

    properties: dict[str, Any] = {}
    required: list[str] = []

    for param_name, param in sig.parameters.items():
        if param_name in bound_keywords:
            continue
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            raise ValueError(
                f"Tool {tool_name!r} cannot expose variadic parameter {param_name!r} in JSON Schema."
            )

        annotation = resolved_hints.get(param_name, param.annotation)
        prop_schema = annotation_to_json_schema(annotation)
        if param.default is not inspect.Parameter.empty:
            prop_schema["default"] = param.default
        else:
            required.append(param_name)
        properties[param_name] = prop_schema

    return {
        "name": tool_name,
        "description": tool_description,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required,
        },
    }


def make_tool_router(
    tools: Iterable[Callable[..., Any]],
) -> Callable[[str, dict[str, Any] | None], Any]:
    """Crea un closure despachador validado a partir de una colección de tools."""
    registry: dict[str, tuple[Callable[..., Any], dict[str, Any]]] = {}
    for tool in tools:
        spec = generate_tool_spec(tool)
        tool_name = cast(str, spec["name"])
        if tool_name in registry:
            raise ValueError(f"Duplicate tool name registered: {tool_name!r}")
        registry[tool_name] = (tool, spec)

    def dispatch(name: str, arguments: dict[str, Any] | None = None) -> Any:
        if name not in registry:
            raise KeyError(f"Unknown tool: {name!r}")
        tool_fn, spec = registry[name]
        args_dict = dict(arguments) if arguments is not None else {}

        params_spec = spec["parameters"]
        allowed_keys = set(params_spec["properties"].keys())
        required_keys = params_spec["required"]

        missing = [req for req in required_keys if req not in args_dict]
        if missing:
            raise ValueError(f"Missing required arguments for {name!r}: {missing}")

        unexpected = sorted(set(args_dict.keys()) - allowed_keys)
        if unexpected:
            raise ValueError(f"Unexpected arguments for {name!r}: {unexpected}")

        return tool_fn(**args_dict)

    return dispatch
