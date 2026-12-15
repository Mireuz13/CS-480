from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

VotingMode = Literal["majority", "length_normalized_sum", "unnormalized_sum"]


@dataclass(frozen=True, slots=True)
class ReasoningSample:
    """One sampled CoT output with raw answer and log-probability statistics."""

    reasoning: str
    raw_answer: str
    logprob_sum: float = 0.0
    token_count: int = 1


@dataclass(frozen=True, slots=True)
class AggregatedAnswer:
    """Result after canonicalizing answers and margining over reasoning paths."""

    canonical_answer: str
    winning_strategy: VotingMode
    raw_counts: dict[str, int]
    canonical_counts: dict[str, int]
    weighted_scores: dict[str, float]


def canonicalize_answer(raw_answer: str) -> str:
    """Normalize prefixes, currency/thousands formatting, decimals, and casing."""
    raise NotImplementedError("Implement answer canonicalization independent of reasoning surface.")


def aggregate_reasoning_paths(
    samples: Sequence[ReasoningSample],
    *,
    mode: VotingMode = "majority",
) -> AggregatedAnswer:
    """Margin out reasoning paths by aggregating over canonicalized answers."""
    raise NotImplementedError("Implement majority, length_normalized_sum, and unnormalized_sum aggregation.")


def compare_voting_strategies(samples: Sequence[ReasoningSample]) -> dict[str, str]:
    """Compare raw-string majority vs canonical voting strategies (Table 1)."""
    raise NotImplementedError("Compare raw_majority vs canonicalized strategies.")
