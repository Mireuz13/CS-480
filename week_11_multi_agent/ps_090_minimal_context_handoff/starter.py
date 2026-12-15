from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChatTurn:
    """Single conversation turn before specialist handoff."""

    role: str
    content: str
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class HandoffBrief:
    """Sanitized minimal handoff brief bounded by token_budget."""

    target_domain: str
    summary_lines: list[str]
    preserved_ids: list[str]
    redacted_count: int
    estimated_tokens: int


def redact_sensitive_tokens(text: str) -> tuple[str, int]:
    """Redact API keys, Bearer tokens, and emails, returning (sanitized, count)."""
    raise NotImplementedError("Implement secret and PII redaction for handoff hygiene.")


def extract_critical_ids(text: str) -> list[str]:
    """Extract unique critical structured IDs (INV-*, ORD-*, TKT-*, TX-*, DEP-*)."""
    raise NotImplementedError("Implement deterministic critical identifier preservation.")


def build_minimal_handoff(
    turns: Sequence[ChatTurn],
    target_domain: str,
    *,
    token_budget: int = 60,
) -> HandoffBrief:
    """Strip noise/PII and distill essential facts within token_budget."""
    raise NotImplementedError("Implement hygiene-aware minimal context handoff.")
