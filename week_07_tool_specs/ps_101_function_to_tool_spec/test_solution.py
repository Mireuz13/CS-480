"""Tests for #101 — Automatic JSON Schema Tool Spec Generator."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Literal

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_101_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
python_type_to_json_schema = mod.python_type_to_json_schema
function_to_tool_spec = mod.function_to_tool_spec


def create_ticket(
    customer_id: str,
    priority: Literal["low", "high"],
    tags: list[str] | None = None,
    dry_run: bool = False,
) -> dict[str, str]:
    """Create a new support ticket in the desk system.

    Args:
        customer_id: Authenticated customer ID.
        priority: Urgency level for SLA routing.
    """
    return {"customer_id": customer_id, "priority": priority}


def test_create_ticket_schema_matches_slide5_contract() -> None:
    """Slide 5 sanity check: bool->boolean, Literal->enum, list|None nullable, required only non-defaults."""
    spec = function_to_tool_spec(create_ticket, strict=True)
    fn_spec = spec["function"]
    params = fn_spec["parameters"]

    assert fn_spec["name"] == "create_ticket"
    assert fn_spec["strict"] is True
    assert params["required"] == ["customer_id", "priority"]
    assert params["additionalProperties"] is False
    assert params["properties"]["priority"]["enum"] == ["low", "high"]
    assert params["properties"]["dry_run"] == {"type": "boolean", "default": False}
    assert params["properties"]["tags"] == {
        "type": ["array", "null"],
        "items": {"type": "string"},
    }
    assert "Authenticated customer ID." in params["properties"]["customer_id"]["description"]


def test_bool_precedes_int_and_resolves_nested_types() -> None:
    assert python_type_to_json_schema(bool) == {"type": "boolean"}
    assert python_type_to_json_schema(int) == {"type": "integer"}
    assert python_type_to_json_schema(float) == {"type": "number"}
    assert python_type_to_json_schema(dict[str, int]) == {
        "type": "object",
        "additionalProperties": {"type": "integer"},
    }


def test_rejects_untyped_params_varargs_and_missing_docstring() -> None:
    def missing_type(x) -> None:  # type: ignore[no-untyped-def]
        """Has doc."""

    def has_kwargs(a: int, **extra: str) -> None:
        """Has doc."""

    def no_doc(a: int) -> None:
        pass

    with pytest.raises(ValueError):
        function_to_tool_spec(missing_type)
    with pytest.raises(ValueError):
        function_to_tool_spec(has_kwargs)
    with pytest.raises(ValueError):
        function_to_tool_spec(no_doc)
