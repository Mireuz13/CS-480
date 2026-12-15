"""#22 — Strict Refusal Guard Against Hallucinated Tool Arguments solution."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ArgumentViolation:
    """Single validation violation describing an invented or invalid tool argument."""

    field: str
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class ToolValidationOutcome:
    """Outcome of strict validation against a JSON Schema parameter contract."""

    valid: bool
    validated_args: dict[str, Any] | None
    violations: tuple[ArgumentViolation, ...] = ()


@dataclass(frozen=True, slots=True)
class StrictParameterContract:
    """Strict JSON-Schema-like contract for tool call argument checking."""

    properties: Mapping[str, Mapping[str, Any]]
    required: Sequence[str] = field(default_factory=tuple)
    additional_properties: bool = False


def _matches_type(val: Any, schema_type: str, prop_schema: Mapping[str, Any], field: str, violations: list[ArgumentViolation]) -> bool:
    if schema_type == "boolean":
        if not isinstance(val, bool):
            violations.append(ArgumentViolation(field, "type_mismatch", f"{field} expects boolean"))
            return False
        return True
    if schema_type == "integer":
        if isinstance(val, bool) or not isinstance(val, int):
            violations.append(
                ArgumentViolation(field, "type_mismatch", f"{field} expects strict integer (not bool/str/float)")
            )
            return False
        return _check_numeric_bounds(float(val), prop_schema, field, violations)
    if schema_type == "number":
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            violations.append(
                ArgumentViolation(field, "type_mismatch", f"{field} expects finite number")
            )
            return False
        return _check_numeric_bounds(float(val), prop_schema, field, violations)
    if schema_type == "string":
        if not isinstance(val, str):
            violations.append(ArgumentViolation(field, "type_mismatch", f"{field} expects string"))
            return False
        min_len = prop_schema.get("minLength", 1)
        if not val.strip() or len(val.strip()) < int(min_len):
            violations.append(
                ArgumentViolation(field, "blank_or_too_short", f"{field} must have length >= {min_len}")
            )
            return False
        return True
    if schema_type == "array":
        if not isinstance(val, list):
            violations.append(ArgumentViolation(field, "type_mismatch", f"{field} expects array/list"))
            return False
        item_schema = prop_schema.get("items")
        if isinstance(item_schema, Mapping):
            item_type = item_schema.get("type")
            if isinstance(item_type, str):
                ok = True
                for idx, item in enumerate(val):
                    if not _matches_type(item, item_type, item_schema, f"{field}[{idx}]", violations):
                        ok = False
                return ok
        return True
    return True


def _check_numeric_bounds(
    num: float, prop_schema: Mapping[str, Any], field: str, violations: list[ArgumentViolation]
) -> bool:
    ok = True
    minimum = prop_schema.get("minimum")
    maximum = prop_schema.get("maximum")
    if minimum is not None and num < float(minimum):
        violations.append(ArgumentViolation(field, "out_of_range", f"{field}={num} < minimum {minimum}"))
        ok = False
    if maximum is not None and num > float(maximum):
        violations.append(ArgumentViolation(field, "out_of_range", f"{field}={num} > maximum {maximum}"))
        ok = False
    return ok


def validate_tool_arguments(
    raw_args: Mapping[str, Any],
    contract: StrictParameterContract,
) -> ToolValidationOutcome:
    """Strictly validate ``raw_args`` without lax coercion, catching bool-as-int and extra keys."""
    if not isinstance(raw_args, Mapping):
        return ToolValidationOutcome(
            valid=False,
            validated_args=None,
            violations=(ArgumentViolation("__root__", "invalid_shape", "Arguments must be a dict"),),
        )

    violations: list[ArgumentViolation] = []

    if not contract.additional_properties:
        for key in sorted(raw_args.keys()):
            if key not in contract.properties:
                violations.append(
                    ArgumentViolation(
                        key,
                        "unknown_argument",
                        f"Invented/undeclared argument {key!r} is forbidden",
                    )
                )

    for req_field in contract.required:
        if req_field not in raw_args or raw_args[req_field] is None:
            violations.append(
                ArgumentViolation(
                    req_field,
                    "missing_required",
                    f"Required argument {req_field!r} is missing or None",
                )
            )

    clean: dict[str, Any] = {}
    for key, val in raw_args.items():
        if key not in contract.properties:
            continue
        prop = contract.properties[key]
        raw_types = prop.get("type")
        allowed_types = [raw_types] if isinstance(raw_types, str) else list(raw_types or ())

        if val is None:
            if "null" in allowed_types:
                clean[key] = None
            elif key not in contract.required:
                violations.append(ArgumentViolation(key, "null_not_allowed", f"{key} cannot be null"))
            continue

        non_null_types = [t for t in allowed_types if t != "null"]
        if len(non_null_types) == 1:
            if not _matches_type(val, non_null_types[0], prop, key, violations):
                continue
        enum_choices = prop.get("enum")
        if enum_choices is not None and val not in enum_choices:
            violations.append(
                ArgumentViolation(
                    key,
                    "invalid_enum",
                    f"{key}={val!r} not in allowed enum {list(enum_choices)!r}",
                )
            )
            continue

        clean[key] = val.strip() if isinstance(val, str) else val

    if violations:
        return ToolValidationOutcome(
            valid=False,
            validated_args=None,
            violations=tuple(violations),
        )
    return ToolValidationOutcome(
        valid=True,
        validated_args=clean,
        violations=(),
    )
