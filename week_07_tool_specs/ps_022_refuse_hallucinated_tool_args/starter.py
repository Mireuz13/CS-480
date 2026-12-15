"""#22 — Strict Refusal Guard Against Hallucinated Tool Arguments."""

from __future__ import annotations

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


def validate_tool_arguments(
    raw_args: Mapping[str, Any],
    contract: StrictParameterContract,
) -> ToolValidationOutcome:
    """Strictly validate ``raw_args`` without lax coercion, catching bool-as-int and extra keys."""
    raise NotImplementedError("Implement strict anti-hallucination argument validator.")
