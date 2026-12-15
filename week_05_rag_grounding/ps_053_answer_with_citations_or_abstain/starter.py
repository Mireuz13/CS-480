"""#53 — Answer With Citations, or Say You Can't."""

from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SourceDocument:
    """Retrieved document available for citation."""

    doc_id: str
    content: str
    source: str = ""


@dataclass(frozen=True, slots=True)
class ModelGeneration:
    """Raw structured/text payload produced by a RAG answer generator."""

    answer: str
    abstained: bool
    abstention_reason: str = ""


class CitedModelProtocol(Protocol):
    """Protocol for offline/live cited answer generation."""

    def generate(self, query: str, docs: Sequence[SourceDocument]) -> ModelGeneration:
        """Produce a grounded answer with [doc_id] citations or explicit abstention."""
        ...


@dataclass(frozen=True, slots=True)
class ValidationOutcome:
    """Outcome of structural citation validation against retrieved IDs."""

    valid: bool
    abstained: bool
    citations: tuple[str, ...]
    phantom_citations: tuple[str, ...]
    error_code: str | None = None


@dataclass(frozen=True, slots=True)
class CitedAnswerResult:
    """Final user-facing answer guaranteed to either cite valid docs or abstain."""

    query: str
    answer: str
    abstained: bool
    citations: tuple[str, ...]
    blocked_ungrounded: bool
    error_code: str | None = None


def parse_bracket_citations(text: str) -> list[str]:
    """Extract unique citation IDs preserving order across [d1], [d1][d2], [d1, d2]."""
    raise NotImplementedError("Implement bracket citation parser.")


def validate_grounded_response(
    raw: ModelGeneration,
    valid_doc_ids: AbstractSet[str],
) -> ValidationOutcome:
    """Validate that non-abstained responses cite >=1 ID and 0 phantom IDs."""
    raise NotImplementedError("Implement grounded response validation.")


def answer_with_citations_or_abstain(
    query: str,
    context_docs: Sequence[SourceDocument],
    model: CitedModelProtocol,
    *,
    default_abstention: str = "No hay evidencia verificable en el contexto recuperado para responder.",
) -> CitedAnswerResult:
    """Return a validated cited answer or safely abstain when ungrounded/empty."""
    raise NotImplementedError("Implement answer-with-citations-or-abstain guard.")
