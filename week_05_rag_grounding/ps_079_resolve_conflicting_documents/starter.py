"""#79 — Conflict Resolution Across Contradictory Retrieved Documents."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol

ConflictStatus = Literal["resolved", "unresolved_conflict", "no_claims"]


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
    raise NotImplementedError("Implement safe ISO date parsing.")


def extract_historical_year(query: str) -> int | None:
    """Detect explicit historical year anchoring in query text (e.g. 'in 2012', 'en 2019')."""
    raise NotImplementedError("Implement historical year detection.")


def resolve_document_conflict(
    query: str,
    claims: Sequence[ClaimEvidence],
    *,
    explicit_target_year: int | None = None,
    formatter: ConflictFormatterProtocol | None = None,
) -> ConflictResolution:
    """Arbitrate conflicting claims using Authority > Recency and safe tie surfacing."""
    raise NotImplementedError("Implement deterministic document conflict resolver.")
