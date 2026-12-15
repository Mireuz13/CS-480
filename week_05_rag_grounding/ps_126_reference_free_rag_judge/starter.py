"""#126 — Reference-Free RAG Triad Judge (CR, GR, AR + Veto Aggregator)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

DiagnosisTag = Literal[
    "pass",
    "parametric_leak",
    "faithfully_useless",
    "context_bloat",
    "honest_abstention",
    "false_abstention",
]


class TriadJudgeProtocol(Protocol):
    """Protocol providing deterministic or model-based atomic judgments over (q, C, a)."""

    def is_chunk_relevant(self, query: str, chunk: str) -> bool:
        """Return True iff ``chunk`` helps answer ``query``."""
        ...

    def is_claim_supported(self, claim: str, context: Sequence[str]) -> bool:
        """Return True iff ``claim`` is entailed strictly by ``context`` (never external weights)."""
        ...

    def score_answer_relevance(
        self,
        query: str,
        answer: str,
        *,
        is_abstention: bool,
    ) -> float:
        """Return relevance score in [0.0, 1.0] measuring whether ``answer`` satisfies ``query``."""
        ...


@dataclass(frozen=True, slots=True)
class TriadEvaluation:
    """Full reference-free evaluation across Context Relevance, Groundedness, and Answer Relevance."""

    context_relevance: float
    groundedness: float
    answer_relevance: float
    overall_score: float
    passed: bool
    vetoed: bool
    diagnosis: DiagnosisTag
    warnings: tuple[str, ...]
    unsupported_claims: tuple[str, ...]


def split_atomic_claims(answer: str) -> list[str]:
    """Split answer into atomic sentence claims while protecting version numbers and decimals."""
    raise NotImplementedError("Implement atomic claim splitter.")


def is_honest_abstention_text(answer: str) -> bool:
    """Detect explicit abstention responses admitting missing evidence."""
    raise NotImplementedError("Implement abstention phrasing check.")


def evaluate_rag_triad(
    query: str,
    retrieved_chunks: Sequence[str],
    answer: str,
    judge: TriadJudgeProtocol,
    *,
    groundedness_veto_threshold: float = 0.8,
    min_overall_score: float = 0.65,
    bloat_threshold: float = 0.35,
) -> TriadEvaluation:
    """Compute CR, GR, AR and safe non-linear vetoed aggregation."""
    raise NotImplementedError("Implement reference-free RAG Triad judge.")
