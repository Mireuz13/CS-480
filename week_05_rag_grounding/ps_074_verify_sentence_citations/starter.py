"""#74 — Per-Sentence Citation and Entailment Verifier."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

SentenceStatus = Literal[
    "supported",
    "abstention",
    "missing_citation",
    "phantom_citation",
    "unsupported_claim",
]


class EntailmentCheckerProtocol(Protocol):
    """Protocol for offline/live natural-language inference support verification."""

    def is_supported(self, claim: str, combined_evidence: str) -> bool:
        """Return True iff ``combined_evidence`` entails ``claim``."""
        ...


@dataclass(frozen=True, slots=True)
class SentenceCheckResult:
    """Verification outcome for a single extracted sentence."""

    index: int
    raw_sentence: str
    claim_text: str
    cited_ids: tuple[str, ...]
    phantom_ids: tuple[str, ...]
    status: SentenceStatus
    supported: bool


@dataclass(frozen=True, slots=True)
class CitationAuditReport:
    """Full per-sentence grounding audit across a model answer."""

    all_passed: bool
    factual_sentence_count: int
    supported_factual_count: int
    support_ratio: float
    phantom_citations: tuple[str, ...]
    sentence_results: tuple[SentenceCheckResult, ...]


def split_sentences(text: str) -> list[str]:
    """Split text into sentences while protecting versions, decimals, URLs, and abbreviations."""
    raise NotImplementedError("Implement protected sentence splitter.")


def is_abstention_or_boilerplate(sentence: str) -> bool:
    """Return True for non-factual abstention statements that should not require a doc citation."""
    raise NotImplementedError("Implement abstention sentence detector.")


def verify_sentence_citations(
    answer: str,
    retrieved_docs: Mapping[str, str],
    entailment_checker: EntailmentCheckerProtocol,
    *,
    extra_abbreviations: Sequence[str] = (),
) -> CitationAuditReport:
    """Audit every sentence for valid citations and joint-passage entailment."""
    raise NotImplementedError("Implement sentence-level citation and entailment verification.")
