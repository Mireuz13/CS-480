"""#119 — Strict Validator for Model-Generated Metadata Filters reference solution."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from typing import Any, Literal, cast

FieldType = Literal["str", "int", "float", "bool"]
Operator = Literal["eq", "ne", "gt", "gte", "lt", "lte", "in"]

_CANONICAL_OPS: dict[str, Operator] = {
    "eq": "eq",
    "$eq": "eq",
    "ne": "ne",
    "$ne": "ne",
    "gt": "gt",
    "$gt": "gt",
    "gte": "gte",
    "$gte": "gte",
    "lt": "lt",
    "$lt": "lt",
    "lte": "lte",
    "$lte": "lte",
    "in": "in",
    "$in": "in",
}


class FilterValidationError(ValueError):
    """Structured error raised when an LLM-generated filter violates policy or schema."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"[{code}] {message}")


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """Allowlisted schema rule for one filterable metadata field."""

    field_type: FieldType
    allowed_operators: AbstractSet[Operator] = frozenset({"eq"})
    allowed_values: AbstractSet[Any] | None = None
    min_value: float | None = None
    max_value: float | None = None


@dataclass(frozen=True, slots=True)
class FilterSchema:
    """Allowlist specification of valid filterable metadata fields."""

    fields: Mapping[str, FieldSpec]
    tenant_keys: AbstractSet[str] = frozenset({"tenant", "tenant_id"})


@dataclass(frozen=True, slots=True)
class FilterPredicate:
    """Validated, canonicalized single filter condition."""

    field: str
    op: Operator
    value: Any


@dataclass(frozen=True, slots=True)
class ValidatedFilter:
    """Compiled filter guaranteed to lock session_tenant and allowlisted predicates only."""

    tenant: str
    predicates: tuple[FilterPredicate, ...] = ()


@dataclass(frozen=True, slots=True)
class MetadataRecord:
    """Sample document record for applying validated filters."""

    doc_id: str
    tenant: str
    metadata: Mapping[str, Any] = field(default_factory=dict)


def _check_scalar_value(val: Any, spec: FieldSpec, field_name: str) -> Any:
    if spec.field_type == "bool":
        if not isinstance(val, bool):
            raise FilterValidationError("type_mismatch", f"{field_name} expects bool, got {type(val).__name__}")
    elif spec.field_type == "int":
        if isinstance(val, bool) or not isinstance(val, int):
            raise FilterValidationError("type_mismatch", f"{field_name} expects int, got {val!r}")
    elif spec.field_type == "float":
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise FilterValidationError("type_mismatch", f"{field_name} expects finite float, got {val!r}")
        val = float(val)
    elif spec.field_type == "str":
        if not isinstance(val, str) or not val.strip():
            raise FilterValidationError("type_mismatch", f"{field_name} expects non-empty str, got {val!r}")
    else:
        raise FilterValidationError("invalid_schema", f"Unsupported field_type {spec.field_type!r}")

    if spec.allowed_values is not None and val not in spec.allowed_values:
        raise FilterValidationError(
            "invalid_enum", f"{field_name}={val!r} not in allowed values {sorted(spec.allowed_values)!r}"
        )
    if spec.field_type in ("int", "float"):
        num = float(val)
        if spec.min_value is not None and num < spec.min_value:
            raise FilterValidationError("out_of_range", f"{field_name}={num} < min {spec.min_value}")
        if spec.max_value is not None and num > spec.max_value:
            raise FilterValidationError("out_of_range", f"{field_name}={num} > max {spec.max_value}")
    return val


def validate_model_filter(
    raw_filter: Any,
    schema: FilterSchema,
    *,
    session_tenant: str,
) -> ValidatedFilter:
    """Validate untrusted LLM filter dict against allowlist schema and bind session_tenant."""
    if not isinstance(session_tenant, str) or not session_tenant.strip():
        raise FilterValidationError("invalid_session", "session_tenant must be a non-empty string")
    locked_tenant = session_tenant.strip()

    if raw_filter is None:
        return ValidatedFilter(tenant=locked_tenant, predicates=())
    if not isinstance(raw_filter, Mapping):
        raise FilterValidationError("malformed_filter", "raw_filter must be a JSON object/mapping")

    predicates: list[FilterPredicate] = []
    for raw_key in sorted(raw_filter.keys()):
        if not isinstance(raw_key, str):
            raise FilterValidationError("invalid_field_name", "Filter keys must be strings")
        raw_val = raw_filter[raw_key]

        if raw_key in schema.tenant_keys:
            if isinstance(raw_val, Mapping):
                # Do not allow complex operators on tenant override
                if set(raw_val.keys()) - {"eq", "$eq"}:
                    raise FilterValidationError("tenant_override_forbidden", "Operators not allowed on tenant")
                raw_val = raw_val.get("eq", raw_val.get("$eq"))
            if raw_val != locked_tenant:
                raise FilterValidationError(
                    "tenant_spoof_blocked",
                    f"Model attempted to override tenant to {raw_val!r}; locked to {locked_tenant!r}",
                )
            continue

        if raw_key not in schema.fields:
            raise FilterValidationError(
                "unknown_field", f"Field {raw_key!r} is not in allowlisted filter fields"
            )

        spec = schema.fields[raw_key]
        if isinstance(raw_val, Mapping):
            if not raw_val:
                raise FilterValidationError("empty_operator_dict", f"Empty operator dict for {raw_key!r}")
            for raw_op, operand in sorted(raw_val.items()):
                canon_op = _CANONICAL_OPS.get(str(raw_op))
                if canon_op is None or canon_op not in spec.allowed_operators:
                    raise FilterValidationError(
                        "disallowed_operator", f"Operator {raw_op!r} is not allowed on {raw_key!r}"
                    )
                if canon_op == "in":
                    if not isinstance(operand, (list, tuple, set, frozenset)) or not operand:
                        raise FilterValidationError("type_mismatch", f"'in' operator on {raw_key!r} expects non-empty list")
                    checked_seq = tuple(_check_scalar_value(item, spec, raw_key) for item in operand)
                    predicates.append(FilterPredicate(field=raw_key, op="in", value=checked_seq))
                else:
                    checked_val = _check_scalar_value(operand, spec, raw_key)
                    predicates.append(FilterPredicate(field=raw_key, op=canon_op, value=checked_val))
        else:
            if "eq" not in spec.allowed_operators:
                raise FilterValidationError(
                    "disallowed_operator", f"Shorthand 'eq' is not allowed on {raw_key!r}"
                )
            checked_val = _check_scalar_value(raw_val, spec, raw_key)
            predicates.append(FilterPredicate(field=raw_key, op="eq", value=checked_val))

    return ValidatedFilter(tenant=locked_tenant, predicates=tuple(predicates))


def _matches_predicate(record_val: Any, pred: FilterPredicate) -> bool:
    if record_val is None:
        return False
    op = pred.op
    target = pred.value
    if op == "eq":
        return bool(record_val == target)
    if op == "ne":
        return bool(record_val != target)
    if op == "in":
        return record_val in cast(Sequence[Any], target)
    if op == "gt":
        return bool(record_val > target)
    if op == "gte":
        return bool(record_val >= target)
    if op == "lt":
        return bool(record_val < target)
    if op == "lte":
        return bool(record_val <= target)
    return False


def apply_validated_filter(
    records: Sequence[MetadataRecord],
    validated: ValidatedFilter,
) -> list[MetadataRecord]:
    """Filter records deterministically using locked tenant and validated predicates."""
    out: list[MetadataRecord] = []
    for rec in records:
        if rec.tenant != validated.tenant:
            continue
        if all(
            pred.field in rec.metadata and _matches_predicate(rec.metadata[pred.field], pred)
            for pred in validated.predicates
        ):
            out.append(rec)
    return out
