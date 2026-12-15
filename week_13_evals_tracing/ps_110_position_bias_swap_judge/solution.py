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


def _map_forward(choice: PositionalChoice) -> CandidateWinner:
    if choice == "first":
        return "A"
    if choice == "second":
        return "B"
    if choice == "tie":
        return "tie"
    raise ValueError(f"Invalid judge choice: {choice!r}")


def _map_swapped(choice: PositionalChoice) -> CandidateWinner:
    if choice == "first":
        return "B"
    if choice == "second":
        return "A"
    if choice == "tie":
        return "tie"
    raise ValueError(f"Invalid judge choice: {choice!r}")


def judge_with_position_swap(
    question: str,
    answer_a: str,
    answer_b: str,
    judge: PairwiseJudge,
) -> DebiasedJudgment:
    """Run (A, B) and (B, A) passes; accept winner only if consistent across swap."""
    fwd = judge.compare(question, answer_a, answer_b)
    swp = judge.compare(question, answer_b, answer_a)

    mapped_fwd = _map_forward(fwd)
    mapped_swp = _map_swapped(swp)
    consistent = mapped_fwd == mapped_swp
    winner: CandidateWinner = mapped_fwd if consistent else "tie"
    pos_bias = (not consistent) and (fwd == swp) and (fwd in {"first", "second"})
    return DebiasedJudgment(
        winner=winner,
        consistent=consistent,
        forward_raw=fwd,
        swapped_raw=swp,
        position_bias_triggered=pos_bias,
    )


def audit_judge_position_bias(judgments: Sequence[DebiasedJudgment]) -> BiasTelemetry:
    """Summarize consistency rate and first-position bias frequency across a batch."""
    if not judgments:
        raise ValueError("judgments must not be empty")
    total = len(judgments)
    consistent_cnt = sum(1 for j in judgments if j.consistent)
    first_bias_cnt = sum(
        1 for j in judgments if (not j.consistent and j.forward_raw == "first" and j.swapped_raw == "first")
    )
    return BiasTelemetry(
        total_pairs=total,
        consistency_rate=consistent_cnt / total,
        first_position_bias_rate=first_bias_cnt / total,
        wins_a=sum(1 for j in judgments if j.winner == "A"),
        wins_b=sum(1 for j in judgments if j.winner == "B"),
        ties=sum(1 for j in judgments if j.winner == "tie"),
    )
