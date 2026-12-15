"""#104 — Self-Healing Actionable Tool Error Messages reference solution."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

_DSN_RE = re.compile(r"\b(?:postgres(?:ql)?|mysql|redis|mongodb)://[^\s'\"`]+", re.I)
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._\-+/=]+", re.I)
_API_KEY_RE = re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{6,}\b")
_POSIX_PATH_RE = re.compile(r"(?:/[a-zA-Z0-9._-]+){2,}(?:\.py|\.json|\.env)?")

_NON_RETRYABLE_CODES = frozenset(
    {
        "permission_denied",
        "forbidden",
        "unauthorized",
        "quota_exhausted",
        "upstream_permanent",
    }
)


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
    cleaned = _DSN_RE.sub("[REDACTED_DSN]", raw_text)
    cleaned = _BEARER_RE.sub("Bearer [REDACTED_TOKEN]", cleaned)
    cleaned = _API_KEY_RE.sub("[REDACTED_KEY]", cleaned)
    cleaned = _POSIX_PATH_RE.sub("[REDACTED_PATH]", cleaned)
    return " ".join(cleaned.strip().split())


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
    if not isinstance(error_code, str) or not error_code.strip():
        raise ValueError("error_code must not be empty")
    if isinstance(max_suggestions, bool) or max_suggestions < 0:
        raise ValueError("max_suggestions must be non-negative int")

    code = error_code.strip().lower()
    safe_msg = redact_sensitive_details(raw_message or "Tool error occurred.")
    is_retryable = code not in _NON_RETRYABLE_CODES

    capped_allowed = tuple(str(v) for v in allowed_values[: max(1, max_suggestions)] if str(v).strip())
    capped_sugg = tuple(str(v) for v in suggestions[:max_suggestions] if str(v).strip())
    clean_field = field.strip() if isinstance(field, str) and field.strip() else None
    clean_fmt = (
        expected_format.strip()
        if isinstance(expected_format, str) and expected_format.strip()
        else None
    )

    if narrator is not None:
        hint = redact_sensitive_details(narrator.rewrite_hint(code, safe_msg))
    elif not is_retryable:
        hint = (
            "Do not retry this tool with altered arguments; inform the user that "
            f"action failed due to {code}."
        )
    else:
        parts: list[str] = []
        if clean_field:
            parts.append(f"Fix parameter '{clean_field}'")
        else:
            parts.append("Correct the invalid tool arguments")
        if clean_fmt:
            parts.append(f"expected format: {clean_fmt}")
        if capped_allowed:
            parts.append(f"choose one of {list(capped_allowed)}")
        if capped_sugg:
            parts.append(f"closest valid matches: {list(capped_sugg)}")
        hint = "; ".join(parts) + "."

    msg_parts = [safe_msg]
    if clean_field:
        msg_parts.append(f"(field={clean_field})")
    if clean_fmt:
        msg_parts.append(f"Expected format: {clean_fmt}.")
    if capped_allowed:
        msg_parts.append(f"Allowed: {', '.join(capped_allowed)}.")

    return ActionableToolError(
        error_code=code,
        retryable=is_retryable,
        field=clean_field,
        message=" ".join(msg_parts).strip(),
        expected_format=clean_fmt,
        allowed_values=capped_allowed,
        suggestions=capped_sugg,
        recovery_hint=hint,
    )
