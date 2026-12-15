from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

PositionalChoice = Literal["first", "second", "tie"]
CandidateWinner = Literal["A", "B", "tie"]


@dataclass(frozen=True, slots=True)
class DebiasedJudgment:
    """Outcome of running conservative two-way pairwise position-swap evaluation."""

    winner: CandidateWinner
    consistent: bool
    forward_raw: PositionalChoice
    swapped_raw: PositionalChoice
    position_bias_triggered: bool


@dataclass(frozen=True, slots=True)
class BiasTelemetry:
    """Batch position-bias statistics across swapped comparisons."""

    total_pairs: int
    consistency_rate: float
    first_position_bias_rate: float
    wins_a: int
    wins_b: int
    ties: int


class PairwiseJudge(Protocol):
    """Pairwise LLM judge selecting first, second, or tie."""

    def compare(self, question: str, first_answer: str, second_answer: str) -> PositionalChoice:
        """Judge two responses presented in explicit first/second slots."""
        ...


def judge_with_position_swap(
    question: str,
    answer_a: str,
    answer_b: str,
    judge: PairwiseJudge,
) -> DebiasedJudgment:
    """Run (A, B) and (B, A) passes; accept winner only if consistent across swap."""
    raise NotImplementedError("Implement conservative pairwise swap debiasing.")


def audit_judge_position_bias(judgments: Sequence[DebiasedJudgment]) -> BiasTelemetry:
    """Summarize consistency rate and first-position bias frequency across a batch."""
    raise NotImplementedError("Implement pairwise position-bias telemetry summary.")
