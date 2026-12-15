"""#79 — Conflict Resolution Across Contradictory Retrieved Documents solution."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol

ConflictStatus = Literal["resolved", "unresolved_conflict", "no_claims"]

_HIST_YEAR_RE = re.compile(r"\b(?:en|in|during|durante|año|year)\s+(19\d{2}|20\d{2})\b", re.I)


@dataclass(frozen=True, slots=True)
class ClaimEvidence:
    """Single factual claim extracted from one retrieved document."""

    doc_id: str
    claim_value: str
    statement: str
    source_type: str
    authority_rank: int
    published_at: date | str | None = None
    similarity_score: float = 0.0


class ConflictFormatterProtocol(Protocol):
    """Optional offline/live narrator for presenting resolved vs conflicted claims."""

    def format_resolution(
        self,
        status: ConflictStatus,
        winners: Sequence[ClaimEvidence],
    ) -> str:
        """Render a user-facing summary citing winner doc_ids."""
        ...


@dataclass(frozen=True, slots=True)
class ConflictResolution:
    """Structured arbitration decision across conflicting sources."""

    query: str
    status: ConflictStatus
    historical_year: int | None
    winning_value: str | None
    winners: tuple[ClaimEvidence, ...]
    superseded_ids: tuple[str, ...]
    summary: str


def parse_iso_date(raw: date | str | None) -> date | None:
    """Safely normalize ``date | ISO string | None`` without TypeError."""
    if raw is None:
        return None
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        cleaned = raw.strip()
        if not cleaned:
            return None
        return date.fromisoformat(cleaned)
    raise ValueError(f"Unsupported date value: {raw!r}")


def extract_historical_year(query: str) -> int | None:
    """Detect explicit historical year anchoring in query text (e.g. 'in 2012', 'en 2019')."""
    match = _HIST_YEAR_RE.search(query)
    if not match:
        return None
    return int(match.group(1))


def _normalize_value(val: str) -> str:
    return " ".join(val.strip().lower().split())


def resolve_document_conflict(
    query: str,
    claims: Sequence[ClaimEvidence],
    *,
    explicit_target_year: int | None = None,
    formatter: ConflictFormatterProtocol | None = None,
) -> ConflictResolution:
    """Arbitrate conflicting claims using Authority > Recency and safe tie surfacing."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if explicit_target_year is not None and (
        isinstance(explicit_target_year, bool) or explicit_target_year < 1900
    ):
        raise ValueError(f"Invalid explicit_target_year: {explicit_target_year!r}")

    cleaned_query = query.strip()
    hist_year = (
        explicit_target_year
        if explicit_target_year is not None
        else extract_historical_year(cleaned_query)
    )

    if not claims:
        return ConflictResolution(
            query=cleaned_query,
            status="no_claims",
            historical_year=hist_year,
            winning_value=None,
            winners=(),
            superseded_ids=(),
            summary="No hay reclamos disponibles para arbitrar.",
        )

    parsed: list[tuple[ClaimEvidence, date | None]] = []
    for c in claims:
        if isinstance(c.authority_rank, bool) or c.authority_rank <= 0:
            raise ValueError(f"authority_rank must be positive int, got {c.authority_rank!r}")
        parsed.append((c, parse_iso_date(c.published_at)))

    pool: list[tuple[ClaimEvidence, date | None]] = parsed
    if hist_year is not None:
        eligible_hist: list[tuple[ClaimEvidence, date | None]] = [
            (c, dt) for (c, dt) in parsed if dt is not None and dt.year <= hist_year
        ]
        if eligible_hist:
            pool = eligible_hist
        else:
            return ConflictResolution(
                query=cleaned_query,
                status="no_claims",
                historical_year=hist_year,
                winning_value=None,
                winners=(),
                superseded_ids=tuple(c.doc_id for c, _ in parsed),
                summary=(
                    f"Ningún documento tiene vigencia comprobable hasta el año histórico {hist_year}."
                ),
            )

    def _priority_key(item: tuple[ClaimEvidence, date | None]) -> tuple[int, int, int, str]:
        c, dt = item
        if dt is None:
            return (c.authority_rank, 1, 0, c.doc_id)
        return (c.authority_rank, 0, -dt.toordinal(), c.doc_id)

    sorted_pool = sorted(pool, key=_priority_key)
    top_auth, top_has_no_date, top_neg_ord, _ = _priority_key(sorted_pool[0])

    # Collect all claims sharing the exact top (authority_rank, published_at) tier.
    # Crucially: DO NOT break ties using similarity_score!
    tier_winners = [
        c
        for (c, dt) in sorted_pool
        if _priority_key((c, dt))[:3] == (top_auth, top_has_no_date, top_neg_ord)
    ]
    winner_ids = {c.doc_id for c in tier_winners}
    superseded = tuple(c.doc_id for c, _ in parsed if c.doc_id not in winner_ids)

    distinct_values = {_normalize_value(c.claim_value) for c in tier_winners}
    if len(distinct_values) > 1:
        status: ConflictStatus = "unresolved_conflict"
        winning_val: str | None = None
        if formatter is not None:
            summary = formatter.format_resolution(status, tier_winners)
        else:
            joined = "; ".join(f"{c.claim_value} [{c.doc_id}]" for c in tier_winners)
            summary = f"Conflicto sin desempate verificable entre fuentes equivalentes: {joined}"
    else:
        status = "resolved"
        winning_val = tier_winners[0].claim_value
        if formatter is not None:
            summary = formatter.format_resolution(status, tier_winners)
        else:
            refs = "".join(f"[{c.doc_id}]" for c in tier_winners)
            summary = f"{winning_val} {refs}".strip()

    return ConflictResolution(
        query=cleaned_query,
        status=status,
        historical_year=hist_year,
        winning_value=winning_val,
        winners=tuple(tier_winners),
        superseded_ids=superseded,
        summary=summary,
    )
