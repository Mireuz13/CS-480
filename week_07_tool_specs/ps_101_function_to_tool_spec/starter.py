"""#101 — Automatic JSON Schema Tool Spec Generator from Typed Python Functions."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def python_type_to_json_schema(annotation: Any) -> dict[str, Any]:
    """Convert a Python type annotation (including Literal, list[T], Optional/Union) to JSON Schema."""
    raise NotImplementedError("Implement recursive Python type -> JSON Schema mapper.")


def function_to_tool_spec(
    fn: Callable[..., Any],
    *,
    name: str | None = None,
    description: str | None = None,
    strict: bool = True,
) -> dict[str, Any]:
    """Inspect a typed Python function and return an OpenAI-style function tool spec dict."""
    raise NotImplementedError("Implement reflection-based tool spec builder.")
