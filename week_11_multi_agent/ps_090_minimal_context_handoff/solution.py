from __future__ import annotations

import re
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


_SECRET_PATTERNS = (
    (re.compile(r"\bBearer\s+[A-Za-z0-9._-]{8,}", flags=re.IGNORECASE), "[REDACTED_TOKEN]"),
    (re.compile(r"\bsk-(?:live|test|proj)?-?[A-Za-z0-9_-]{6,}"), "[REDACTED_SECRET]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
)
_ID_RE = re.compile(r"\b(?:INV|ORD|TKT|TX|DEP)-\d+\b")
_NOISE_TAGS = {"chitchat", "greeting", "smalltalk", "unrelated"}
_GREETING_RE = re.compile(
    r"^(?:hi|hello|hey|thanks|thank you|bye|good morning|hola|gracias)[\s!.,?]*$",
    flags=re.IGNORECASE,
)


def redact_sensitive_tokens(text: str) -> tuple[str, int]:
    """Redact API keys, Bearer tokens, and emails, returning (sanitized, count)."""
    count = 0
    cleaned = text
    for pattern, replacement in _SECRET_PATTERNS:
        cleaned, hits = pattern.subn(replacement, cleaned)
        count += hits
    return cleaned, count


def extract_critical_ids(text: str) -> list[str]:
    """Extract unique critical structured IDs (INV-*, ORD-*, TKT-*, TX-*, DEP-*)."""
    seen: list[str] = []
    for item in _ID_RE.findall(text):
        if item not in seen:
            seen.append(item)
    return seen


def _count_words(lines: Sequence[str]) -> int:
    return sum(len(line.split()) for line in lines)


def _trim_line_to_budget(line: str, max_words: int) -> str:
    words = line.split()
    if len(words) <= max_words:
        return line
    if max_words <= 0:
        return ""
    return " ".join(words[:max_words])


def build_minimal_handoff(
    turns: Sequence[ChatTurn],
    target_domain: str,
    *,
    token_budget: int = 60,
) -> HandoffBrief:
    """Strip noise/PII and distill essential facts within token_budget."""
    if token_budget < 1:
        raise ValueError("token_budget must be positive")

    domain_key = target_domain.strip().lower()
    scored_turns: list[tuple[int, int, str, list[str], int]] = []

    for idx, turn in enumerate(turns):
        tags_low = {t.strip().lower() for t in turn.tags}
        if tags_low & _NOISE_TAGS:
            continue
        raw = " ".join(turn.content.split())
        if not raw or _GREETING_RE.match(raw):
            continue

        ids = extract_critical_ids(raw)
        sanitized, redactions = redact_sensitive_tokens(raw)
        score = 0
        if domain_key and (domain_key in tags_low or domain_key in raw.lower()):
            score += 3
        if ids:
            score += 2
        if score == 0 and turn.tags:
            # Explicit non-matching domain tag with zero IDs -> drop unrelated chatter
            continue
        scored_turns.append((score, idx, f"[{turn.role}] {sanitized}", ids, redactions))

    # Preserve high-signal turns (domain + IDs) while retaining chronological order among kept turns
    # Always protect critical IDs first in token budget accounting if needed.
    all_ids: list[str] = []
    total_redactions = 0
    for _score, _idx, _line, ids, red in scored_turns:
        total_redactions += red
        for item in ids:
            if item not in all_ids:
                all_ids.append(item)

    id_words = len(all_ids)
    line_budget = max(0, token_budget - id_words)

    # Greedily allocate lines from highest priority, then re-sort kept indices chronologically
    ranked = sorted(scored_turns, key=lambda item: (-item[0], -item[1]))
    chosen_indices: list[tuple[int, str]] = []
    used_words = 0

    for _score, idx, line, _ids, _red in ranked:
        remaining = line_budget - used_words
        if remaining <= 0:
            break
        words_needed = len(line.split())
        if words_needed <= remaining:
            chosen_indices.append((idx, line))
            used_words += words_needed
        elif not chosen_indices:
            trimmed = _trim_line_to_budget(line, remaining)
            if trimmed:
                chosen_indices.append((idx, trimmed))
                used_words += len(trimmed.split())

    chosen_indices.sort(key=lambda item: item[0])
    summary_lines = [line for _, line in chosen_indices]
    estimated = _count_words(summary_lines) + (1 if all_ids else 0) * len(all_ids)
    # Ensure strict bound even on tight budgets
    while estimated > token_budget and summary_lines:
        summary_lines.pop(0)
        estimated = _count_words(summary_lines) + len(all_ids)

    return HandoffBrief(
        target_domain=target_domain,
        summary_lines=summary_lines,
        preserved_ids=all_ids,
        redacted_count=total_redactions,
        estimated_tokens=min(token_budget, estimated),
    )
