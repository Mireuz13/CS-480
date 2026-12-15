"""Tests for #22 — Strict Refusal Guard Against Hallucinated Tool Arguments."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path
from types import ModuleType

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_022_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
StrictParameterContract = mod.StrictParameterContract
validate_tool_arguments = mod.validate_tool_arguments


def _refund_contract() -> StrictParameterContract:
    return StrictParameterContract(
        properties={
            "invoice_id": {"type": "string", "minLength": 4},
            "amount_cents": {"type": "integer", "minimum": 1, "maximum": 50000},
            "reason": {"type": "string", "enum": ["duplicate", "service_outage"]},
            "tags": {"type": ["array", "null"], "items": {"type": "string", "minLength": 1}},
        },
        required=("invoice_id", "amount_cents"),
        additional_properties=False,
    )


def test_accepts_valid_arguments_and_strips_strings() -> None:
    out = validate_tool_arguments(
        {"invoice_id": " INV-9 ", "amount_cents": 2500, "reason": "duplicate", "tags": None},
        _refund_contract(),
    )
    assert out.valid is True
    assert out.validated_args == {
        "invoice_id": "INV-9",
        "amount_cents": 2500,
        "reason": "duplicate",
        "tags": None,
    }


def test_blocks_bool_as_int_and_typo_unknown_key_together() -> None:
    """Slide 5 sanity check: refuses bool impersonating int AND hallucinated typo key 'reazon'."""
    out = validate_tool_arguments(
        {"invoice_id": "INV-9", "amount_cents": True, "reazon": "service_outage"},
        _refund_contract(),
    )
    assert out.valid is False
    assert out.validated_args is None
    codes = {(v.field, v.code) for v in out.violations}
    assert ("amount_cents", "type_mismatch") in codes
    assert ("reazon", "unknown_argument") in codes


def test_blocks_string_coercion_out_of_range_enum_and_nan() -> None:
    c = _refund_contract()
    out_str_int = validate_tool_arguments({"invoice_id": "INV-9", "amount_cents": "100"}, c)
    assert not out_str_int.valid and out_str_int.violations[0].code == "type_mismatch"

    out_range = validate_tool_arguments({"invoice_id": "INV-9", "amount_cents": 99999}, c)
    assert not out_range.valid and out_range.violations[0].code == "out_of_range"

    out_enum = validate_tool_arguments(
        {"invoice_id": "INV-9", "amount_cents": 100, "reason": "vip_discount"}, c
    )
    assert not out_enum.valid and out_enum.violations[0].code == "invalid_enum"

    num_contract = StrictParameterContract(properties={"temp": {"type": "number"}})
    assert not validate_tool_arguments({"temp": math.nan}, num_contract).valid


def test_blocks_missing_required_and_blank_strings() -> None:
    out = validate_tool_arguments({"invoice_id": "   "}, _refund_contract())
    assert not out.valid
    codes = {(v.field, v.code) for v in out.violations}
    assert ("invoice_id", "blank_or_too_short") in codes
    assert ("amount_cents", "missing_required") in codes
