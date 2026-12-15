"""#101 — Automatic JSON Schema Tool Spec Generator solution."""

from __future__ import annotations

import inspect
import types
from collections.abc import Callable
from typing import Any, Literal, Union, get_args, get_origin, get_type_hints


def python_type_to_json_schema(annotation: Any) -> dict[str, Any]:
    """Convert a Python type annotation (including Literal, list[T], Optional/Union) to JSON Schema."""
    # Check bool before int because issubclass(bool, int) is True in Python!
    if annotation is bool:
        return {"type": "boolean"}
    if annotation is int:
        return {"type": "integer"}
    if annotation is float:
        return {"type": "number"}
    if annotation is str:
        return {"type": "string"}
    if annotation is type(None):
        return {"type": "null"}

    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin is Literal:
        values = list(args)
        if not values:
            raise ValueError("Literal type must specify at least one choice")
        first = values[0]
        if isinstance(first, bool):
            val_type = "boolean"
        elif isinstance(first, int):
            val_type = "integer"
        elif isinstance(first, float):
            val_type = "number"
        elif isinstance(first, str):
            val_type = "string"
        else:
            raise ValueError(f"Unsupported Literal member type: {type(first).__name__}")
        return {"type": val_type, "enum": values}

    if origin in (list, tuple):
        if args:
            # Handle fixed tuple[T, ...] vs list[T]
            inner = args[0] if (len(args) == 2 and args[1] is Ellipsis) or origin is list else args[0]
            return {"type": "array", "items": python_type_to_json_schema(inner)}
        return {"type": "array"}

    if origin is dict:
        if len(args) == 2:
            if args[0] is not str:
                raise ValueError("JSON object dictionary keys must be str")
            return {
                "type": "object",
                "additionalProperties": python_type_to_json_schema(args[1]),
            }
        return {"type": "object"}

    if origin in (Union, types.UnionType):
        non_none = [a for a in args if a is not type(None)]
        has_none = len(non_none) < len(args)
        if len(non_none) == 1 and has_none:
            base = python_type_to_json_schema(non_none[0])
            base_type = base.get("type")
            if isinstance(base_type, str):
                out = dict(base)
                out["type"] = [base_type, "null"]
                return out
            return {"anyOf": [base, {"type": "null"}]}
        return {"anyOf": [python_type_to_json_schema(a) for a in args]}

    raise ValueError(f"Unsupported parameter type annotation: {annotation!r}")


def _extract_param_descriptions(docstring: str | None) -> dict[str, str]:
    if not docstring:
        return {}
    descs: dict[str, str] = {}
    in_args = False
    for line in docstring.splitlines():
        stripped = line.strip()
        if stripped in ("Args:", "Arguments:", "Parameters:"):
            in_args = True
            continue
        if in_args:
            if not stripped:
                continue
            if stripped.endswith(":") and " " not in stripped:
                break
            if ":" in stripped:
                pname, pdesc = stripped.split(":", 1)
                clean_name = pname.split("(", 1)[0].strip()
                if clean_name and clean_name.isidentifier():
                    descs[clean_name] = pdesc.strip()
    return descs


def function_to_tool_spec(
    fn: Callable[..., Any],
    *,
    name: str | None = None,
    description: str | None = None,
    strict: bool = True,
) -> dict[str, Any]:
    """Inspect a typed Python function and return an OpenAI-style function tool spec dict."""
    if not callable(fn):
        raise ValueError("fn must be callable")
    tool_name = (name if name is not None else getattr(fn, "__name__", "")).strip()
    if not tool_name:
        raise ValueError("Tool name must not be empty")

    raw_doc = inspect.getdoc(fn) or ""
    if description is not None:
        tool_desc = description.strip()
    else:
        tool_desc = raw_doc.splitlines()[0].strip() if raw_doc else ""
    if not tool_desc:
        raise ValueError(f"Tool {tool_name!r} requires a non-empty description or docstring")

    sig = inspect.signature(fn)
    try:
        hints = get_type_hints(fn)
    except Exception:
        hints = {}
    param_docs = _extract_param_descriptions(raw_doc)

    properties: dict[str, dict[str, Any]] = {}
    required: list[str] = []

    for param_name, param in sig.parameters.items():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            raise ValueError(
                f"Tool {tool_name!r} parameter {param_name!r} cannot use *args or **kwargs"
            )
        annotation = hints.get(param_name, param.annotation)
        if annotation is inspect.Parameter.empty:
            raise ValueError(
                f"Tool {tool_name!r} parameter {param_name!r} is missing a type annotation"
            )
        prop_schema = python_type_to_json_schema(annotation)
        if param_name in param_docs:
            prop_schema["description"] = param_docs[param_name]
        if param.default is inspect.Parameter.empty:
            required.append(param_name)
        elif param.default is not None:
            prop_schema["default"] = param.default
        properties[param_name] = prop_schema

    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": not strict,
    }
    return {
        "type": "function",
        "function": {
            "name": tool_name,
            "description": tool_desc,
            "strict": strict,
            "parameters": parameters_schema,
        },
    }
