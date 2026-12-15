"""#53 — Answer With Citations, or Say You Can't reference solution."""

from __future__ import annotations

import re
from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Protocol

_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_DOC_ID_RE = re.compile(r"[A-Za-z0-9_.:-]+")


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
    seen: set[str] = set()
    citations: list[str] = []
    for bracket_body in _BRACKET_RE.findall(text):
        for piece in bracket_body.split(","):
            token = piece.strip()
            if token and _DOC_ID_RE.fullmatch(token) and token not in seen:
                seen.add(token)
                citations.append(token)
    return citations


def validate_grounded_response(
    raw: ModelGeneration,
    valid_doc_ids: AbstractSet[str],
) -> ValidationOutcome:
    """Validate that non-abstained responses cite >=1 ID and 0 phantom IDs."""
    text = raw.answer.strip()
    cited = tuple(parse_bracket_citations(text))
    phantoms = tuple(cid for cid in cited if cid not in valid_doc_ids)

    if raw.abstained:
        if phantoms:
            return ValidationOutcome(
                valid=False,
                abstained=True,
                citations=cited,
                phantom_citations=phantoms,
                error_code="phantom_citations",
            )
        return ValidationOutcome(
            valid=True,
            abstained=True,
            citations=cited,
            phantom_citations=(),
            error_code=None,
        )

    if not text:
        return ValidationOutcome(
            valid=False,
            abstained=False,
            citations=(),
            phantom_citations=(),
            error_code="empty_answer",
        )
    if not cited:
        return ValidationOutcome(
            valid=False,
            abstained=False,
            citations=(),
            phantom_citations=(),
            error_code="missing_citations",
        )
    if phantoms:
        return ValidationOutcome(
            valid=False,
            abstained=False,
            citations=cited,
            phantom_citations=phantoms,
            error_code="phantom_citations",
        )
    return ValidationOutcome(
        valid=True,
        abstained=False,
        citations=cited,
        phantom_citations=(),
        error_code=None,
    )


def answer_with_citations_or_abstain(
    query: str,
    context_docs: Sequence[SourceDocument],
    model: CitedModelProtocol,
    *,
    default_abstention: str = "No hay evidencia verificable en el contexto recuperado para responder.",
) -> CitedAnswerResult:
    """Return a validated cited answer or safely abstain when ungrounded/empty."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if not isinstance(default_abstention, str) or not default_abstention.strip():
        raise ValueError("default_abstention must be a non-empty string")

    cleaned_query = query.strip()
    if not context_docs:
        return CitedAnswerResult(
            query=cleaned_query,
            answer=default_abstention.strip(),
            abstained=True,
            citations=(),
            blocked_ungrounded=False,
            error_code="no_context",
        )

    valid_ids = {doc.doc_id for doc in context_docs}
    raw = model.generate(cleaned_query, context_docs)
    outcome = validate_grounded_response(raw, valid_ids)

    if raw.abstained and outcome.valid:
        reason_suffix = f" ({raw.abstention_reason.strip()})" if raw.abstention_reason.strip() else ""
        ans = raw.answer.strip() or f"{default_abstention.strip()}{reason_suffix}"
        return CitedAnswerResult(
            query=cleaned_query,
            answer=ans,
            abstained=True,
            citations=outcome.citations,
            blocked_ungrounded=False,
            error_code=None,
        )

    if not outcome.valid:
        return CitedAnswerResult(
            query=cleaned_query,
            answer=default_abstention.strip(),
            abstained=True,
            citations=(),
            blocked_ungrounded=True,
            error_code=outcome.error_code,
        )

    return CitedAnswerResult(
        query=cleaned_query,
        answer=raw.answer.strip(),
        abstained=False,
        citations=outcome.citations,
        blocked_ungrounded=False,
        error_code=None,
    )
