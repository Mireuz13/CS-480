"""#26 — Calibrated Abstention Engine (Self-RAG Critique Gate)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

IsRelLabel = Literal["relevant", "irrelevant"]
IsSupLabel = Literal["fully_supported", "partially_supported", "no_support"]
AbstentionReason = Literal[
    "none",
    "no_passages_retrieved",
    "all_passages_irrelevant",
    "insufficient_support",
]


@dataclass(frozen=True, slots=True)
class CritiqueWeights:
    """Test-time Self-RAG Eq. 4 preference weights."""

    w_rel: float = 1.0
    w_sup: float = 1.0
    w_use: float = 0.5


@dataclass(frozen=True, slots=True)
class PassageCandidate:
    """Candidate continuation tied to one passage and its Self-RAG critique signals."""

    doc_id: str
    passage: str
    candidate_answer: str
    base_prob: float
    isrel: IsRelLabel
    rel_prob: float
    issup: IsSupLabel
    sup_prob: float
    isuse_prob: float


class PassageRetrieverProtocol(Protocol):
    """Protocol for passage retrieval when Retrieve=yes triggers."""

    def retrieve(self, query: str) -> Sequence[tuple[str, str]]:
        """Return ``(doc_id, passage_text)`` pairs."""
        ...


class SelfRAGCriticProtocol(Protocol):
    """Protocol for offline/live Self-RAG critique scoring."""

    def retrieval_probability(self, query: str) -> float:
        """Return calibrated p(Retrieve=yes | query) in [0.0, 1.0]."""
        ...

    def evaluate_passage(
        self, query: str, doc_id: str, passage: str
    ) -> PassageCandidate:
        """Draft candidate answer and emit ISREL/ISSUP/ISUSE probabilities."""
        ...


class DirectGeneratorProtocol(Protocol):
    """Protocol for direct non-retrieval generation when Retrieve=no."""

    def generate_direct(self, query: str) -> str:
        """Return response when external evidence is not needed."""
        ...


@dataclass(frozen=True, slots=True)
class ScoredCandidate:
    """Accepted passage candidate with computed Self-RAG Eq. 4 segment score."""

    candidate: PassageCandidate
    segment_score: float


@dataclass(frozen=True, slots=True)
class AbstentionDecision:
    """Final Self-RAG decision recording retrieval gating, support, or abstention."""

    query: str
    retrieved_used: bool
    abstained: bool
    reason: AbstentionReason
    answer: str
    chosen_doc_id: str | None
    ranked_candidates: tuple[ScoredCandidate, ...]


def compute_segment_score(
    candidate: PassageCandidate,
    weights: CritiqueWeights,
) -> float:
    """Compute Self-RAG segment score: base_prob + w_rel*s_rel + w_sup*s_sup + w_use*s_use."""
    raise NotImplementedError("Implement Self-RAG Eq. 3-4 segment scoring.")


def filter_and_rank_candidates(
    candidates: Sequence[PassageCandidate],
    weights: CritiqueWeights,
    *,
    strict_support: bool = True,
) -> list[ScoredCandidate]:
    """Filter out irrelevant / unsupported candidates and rank descending by score."""
    raise NotImplementedError("Implement hard critique filtering and ranking.")


def decide_with_abstention(
    query: str,
    retriever: PassageRetrieverProtocol,
    critic: SelfRAGCriticProtocol,
    direct_generator: DirectGeneratorProtocol,
    *,
    delta: float = 0.2,
    weights: CritiqueWeights | None = None,
    strict_support: bool = True,
    abstention_message: str = "No cuento con evidencia verificable suficiente para responder.",
) -> AbstentionDecision:
    """Run adaptive retrieval gating + hard critique abstention check."""
    raise NotImplementedError("Implement Self-RAG calibrated abstention controller.")
