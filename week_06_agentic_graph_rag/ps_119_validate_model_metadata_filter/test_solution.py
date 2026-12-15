"""Tests for #119 — Strict Validator for Model-Generated Metadata Filters."""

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
    module_name = f"ps_119_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
FieldSpec = mod.FieldSpec
FilterSchema = mod.FilterSchema
FilterValidationError = mod.FilterValidationError
MetadataRecord = mod.MetadataRecord
validate_model_filter = mod.validate_model_filter
apply_validated_filter = mod.apply_validated_filter


def _schema() -> FilterSchema:
    return FilterSchema(
        fields={
            "year": FieldSpec(
                field_type="int",
                allowed_operators=frozenset({"eq", "gte", "lte"}),
                min_value=2018,
                max_value=2030,
            ),
            "domain": FieldSpec(
                field_type="str",
                allowed_operators=frozenset({"eq", "in"}),
                allowed_values=frozenset({"billing", "infra", "legal"}),
            ),
            "deprecated": FieldSpec(
                field_type="bool",
                allowed_operators=frozenset({"eq"}),
            ),
        }
    )


def test_valid_filter_binds_session_tenant_and_filters_records() -> None:
    validated = validate_model_filter(
        {"year": {"$gte": 2024}, "domain": "billing", "deprecated": False},
        _schema(),
        session_tenant="acme",
    )
    assert validated.tenant == "acme"
    records = [
        MetadataRecord("r1", "acme", {"year": 2025, "domain": "billing", "deprecated": False}),
        MetadataRecord("r2", "beta", {"year": 2025, "domain": "billing", "deprecated": False}),
        MetadataRecord("r3", "acme", {"year": 2023, "domain": "billing", "deprecated": False}),
        MetadataRecord("r4", "acme", {"year": 2025, "domain": "legal", "deprecated": False}),
    ]
    matched = apply_validated_filter(records, validated)
    assert [r.doc_id for r in matched] == ["r1"]


def test_blocks_unknown_fields_and_tenant_spoofing() -> None:
    """Slide 5 check: raw_filter attempting cross-tenant override and unknown field fails cleanly."""
    with pytest.raises(FilterValidationError) as exc_unknown:
        validate_model_filter({"secret_tier": "vip"}, _schema(), session_tenant="acme")
    assert exc_unknown.value.code == "unknown_field"

    with pytest.raises(FilterValidationError) as exc_spoof:
        validate_model_filter({"tenant": "beta", "year": 2024}, _schema(), session_tenant="acme")
    assert exc_spoof.value.code == "tenant_spoof_blocked"


def test_blocks_bool_as_int_bad_operators_and_invalid_enum() -> None:
    with pytest.raises(FilterValidationError) as exc_bool:
        validate_model_filter({"year": True}, _schema(), session_tenant="acme")
    assert exc_bool.value.code == "type_mismatch"

    with pytest.raises(FilterValidationError) as exc_str_int:
        validate_model_filter({"year": "2024"}, _schema(), session_tenant="acme")
    assert exc_str_int.value.code == "type_mismatch"

    with pytest.raises(FilterValidationError) as exc_op:
        validate_model_filter({"year": {"$ne": 2024}}, _schema(), session_tenant="acme")
    assert exc_op.value.code == "disallowed_operator"

    with pytest.raises(FilterValidationError) as exc_enum:
        validate_model_filter({"domain": "hr_secrets"}, _schema(), session_tenant="acme")
    assert exc_enum.value.code == "invalid_enum"


def test_empty_or_none_filter_still_enforces_locked_tenant() -> None:
    v_none = validate_model_filter(None, _schema(), session_tenant="acme")
    assert v_none.tenant == "acme"
    assert v_none.predicates == ()

    with pytest.raises(FilterValidationError):
        validate_model_filter(["year"], _schema(), session_tenant="acme")
    with pytest.raises(FilterValidationError):
        validate_model_filter({"year": 1990}, _schema(), session_tenant="acme")
