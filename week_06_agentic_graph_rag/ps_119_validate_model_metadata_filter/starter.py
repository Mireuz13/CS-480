"""#119 — Strict Validator for Model-Generated Metadata Filters."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from typing import Any, Literal

FieldType = Literal["str", "int", "float", "bool"]
Operator = Literal["eq", "ne", "gt", "gte", "lt", "lte", "in"]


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


def validate_model_filter(
    raw_filter: Any,
    schema: FilterSchema,
    *,
    session_tenant: str,
) -> ValidatedFilter:
    """Validate untrusted LLM filter dict against allowlist schema and bind session_tenant."""
    raise NotImplementedError("Implement strict LLM metadata filter validation.")


def apply_validated_filter(
    records: Sequence[MetadataRecord],
    validated: ValidatedFilter,
) -> list[MetadataRecord]:
    """Filter records deterministically using locked tenant and validated predicates."""
    raise NotImplementedError("Implement execution of validated metadata filter.")
