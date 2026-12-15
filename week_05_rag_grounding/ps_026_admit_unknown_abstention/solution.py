"""#26 — Calibrated Abstention Engine (Self-RAG Critique Gate) reference solution."""

from __future__ import annotations

import math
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


def _validate_unit_float(val: float, name: str) -> float:
    if isinstance(val, bool) or not math.isfinite(val) or not (0.0 <= val <= 1.0):
        raise ValueError(f"{name} must be finite and in [0.0, 1.0], got {val!r}")
    return float(val)


def compute_segment_score(
    candidate: PassageCandidate,
    weights: CritiqueWeights,
) -> float:
    """Compute Self-RAG segment score: base_prob + w_rel*s_rel + w_sup*s_sup + w_use*s_use."""
    base_p = _validate_unit_float(candidate.base_prob, "base_prob")
    s_rel = _validate_unit_float(candidate.rel_prob, "rel_prob")
    s_sup = _validate_unit_float(candidate.sup_prob, "sup_prob")
    s_use = _validate_unit_float(candidate.isuse_prob, "isuse_prob")
    return float(
        base_p
        + weights.w_rel * s_rel
        + weights.w_sup * s_sup
        + weights.w_use * s_use
    )


def filter_and_rank_candidates(
    candidates: Sequence[PassageCandidate],
    weights: CritiqueWeights,
    *,
    strict_support: bool = True,
) -> list[ScoredCandidate]:
    """Filter out irrelevant / unsupported candidates and rank descending by score."""
    accepted: list[ScoredCandidate] = []
    for cand in candidates:
        if cand.isrel != "relevant":
            continue
        if cand.issup == "no_support":
            continue
        if strict_support and cand.issup == "partially_supported":
            continue
        if not cand.candidate_answer.strip():
            continue
        score = compute_segment_score(cand, weights)
        accepted.append(ScoredCandidate(candidate=cand, segment_score=score))

    accepted.sort(key=lambda sc: (-sc.segment_score, sc.candidate.doc_id))
    return accepted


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
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if not isinstance(abstention_message, str) or not abstention_message.strip():
        raise ValueError("abstention_message must be a non-empty string")
    _validate_unit_float(delta, "delta")

    cleaned_query = query.strip()
    active_weights = weights if weights is not None else CritiqueWeights()
    p_ret = _validate_unit_float(critic.retrieval_probability(cleaned_query), "p_retrieve_yes")

    # Retrieve=no: open-ended / non-factual task answers directly without abstaining.
    if p_ret <= delta:
        direct_ans = direct_generator.generate_direct(cleaned_query).strip()
        if not direct_ans:
            raise ValueError("direct_generator returned empty response for Retrieve=no")
        return AbstentionDecision(
            query=cleaned_query,
            retrieved_used=False,
            abstained=False,
            reason="none",
            answer=direct_ans,
            chosen_doc_id=None,
            ranked_candidates=(),
        )

    passages = list(retriever.retrieve(cleaned_query))
    if not passages:
        return AbstentionDecision(
            query=cleaned_query,
            retrieved_used=True,
            abstained=True,
            reason="no_passages_retrieved",
            answer=abstention_message.strip(),
            chosen_doc_id=None,
            ranked_candidates=(),
        )

    evaluated = [
        critic.evaluate_passage(cleaned_query, doc_id, text)
        for doc_id, text in passages
    ]
    ranked = filter_and_rank_candidates(
        evaluated,
        active_weights,
        strict_support=strict_support,
    )
    if not ranked:
        has_any_relevant = any(c.isrel == "relevant" for c in evaluated)
        reason: AbstentionReason = (
            "insufficient_support" if has_any_relevant else "all_passages_irrelevant"
        )
        return AbstentionDecision(
            query=cleaned_query,
            retrieved_used=True,
            abstained=True,
            reason=reason,
            answer=abstention_message.strip(),
            chosen_doc_id=None,
            ranked_candidates=(),
        )

    winner = ranked[0]
    return AbstentionDecision(
        query=cleaned_query,
        retrieved_used=True,
        abstained=False,
        reason="none",
        answer=winner.candidate.candidate_answer.strip(),
        chosen_doc_id=winner.candidate.doc_id,
        ranked_candidates=tuple(ranked),
    )
