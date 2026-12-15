"""Tests for #21 — Dispatch a Model's Tool Call."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_021_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ModelToolCall = mod.ModelToolCall
ToolRegistry = mod.ToolRegistry


def get_order(order_id: str, include_items: bool = False) -> dict[str, object]:
    if order_id == "ORD-999":
        raise LookupError("Order ORD-999 does not exist")
    return {"order_id": order_id, "status": "shipped", "items": ["sku_1"] if include_items else []}


def _secret_internal_helper() -> str:
    return "danger"


def test_dispatches_registered_tool_preserving_call_id() -> None:
    reg = ToolRegistry()
    reg.register(get_order)
    res = reg.dispatch(
        ModelToolCall("call_abc", "get_order", '{"order_id": "ORD-1", "include_items": true}')
    )
    assert res.ok is True
    assert res.call_id == "call_abc"
    assert res.output == {"order_id": "ORD-1", "status": "shipped", "items": ["sku_1"]}


def test_rejects_unregistered_or_private_tool_without_globals_lookup() -> None:
    reg = ToolRegistry()
    reg.register(get_order)
    res = reg.dispatch(ModelToolCall("call_1", "_secret_internal_helper", "{}"))
    assert res.ok is False
    assert res.call_id == "call_1"
    assert res.error_code == "unknown_tool"

    with pytest.raises(ValueError):
        reg.register(_secret_internal_helper)
    with pytest.raises(ValueError):
        reg.register(get_order)


def test_handles_malformed_json_non_object_and_signature_errors() -> None:
    reg = ToolRegistry()
    reg.register(get_order)

    bad_json = reg.dispatch(ModelToolCall("c1", "get_order", "{broken"))
    assert not bad_json.ok and bad_json.error_code == "invalid_json" and bad_json.call_id == "c1"

    non_dict = reg.dispatch(ModelToolCall("c2", "get_order", "[1, 2, 3]"))
    assert not non_dict.ok and non_dict.error_code == "invalid_arguments_shape"

    wrong_args = reg.dispatch(ModelToolCall("c3", "get_order", '{"unknown_param": 1}'))
    assert not wrong_args.ok and wrong_args.error_code == "invalid_arguments"


def test_catches_business_exception_as_recoverable_tool_result() -> None:
    reg = ToolRegistry()
    reg.register(get_order)
    err = reg.dispatch(ModelToolCall("c4", "get_order", '{"order_id": "ORD-999"}'))
    assert not err.ok
    assert err.call_id == "c4"
    assert err.error_code == "tool_execution_error"
    assert "ORD-999" in (err.error_message or "")
    assert reg.registered_names() == ("get_order",)
