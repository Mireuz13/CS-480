"""#104 — Self-Healing Actionable Tool Error Messages (DEBUG EXERCISE)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ActionableToolError:
    """Structured tool error returned as observation to guide model self-repair."""

    error_code: str
    retryable: bool
    field: str | None
    message: str
    expected_format: str | None = None
    allowed_values: tuple[str, ...] = ()
    suggestions: tuple[str, ...] = ()
    recovery_hint: str = ""


class ToolFailureNarratorProtocol(Protocol):
    """Optional external LLM error-to-hint rewriter."""

    def rewrite_hint(self, error_code: str, raw_message: str) -> str:
        """Return safe recovery guidance."""
        ...


def redact_sensitive_details(raw_text: str) -> str:
    """Redact DB DSN credentials, bearer/API keys, and internal server paths."""
    # BUG 1: passes internal credentials and server file paths through verbatim!
    return raw_text


def format_actionable_tool_error(
    error_code: str,
    raw_message: str,
    *,
    field: str | None = None,
    expected_format: str | None = None,
    allowed_values: Sequence[str] = (),
    suggestions: Sequence[str] = (),
    max_suggestions: int = 3,
    narrator: ToolFailureNarratorProtocol | None = None,
) -> ActionableToolError:
    """Build sanitized, bounded, self-healing error feedback for LLM tool loops."""
    _ = (field, expected_format, max_suggestions, narrator)
    # BUG 2: marks EVERY failure including permission_denied as retryable=True!
    # BUG 3: strips field / expected_format and returns opaque generic message!
    # BUG 4: dumps unbounded allowed_values & suggestions directly into memory!
    return ActionableToolError(
        error_code=error_code,
        retryable=True,
        field=None,
        message=f"Error ({error_code}): {redact_sensitive_details(raw_message)}",
        expected_format=None,
        allowed_values=tuple(allowed_values),
        suggestions=tuple(suggestions),
        recovery_hint="Try calling the tool again.",
    )
