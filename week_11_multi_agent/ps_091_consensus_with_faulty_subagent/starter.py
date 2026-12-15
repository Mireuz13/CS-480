from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class SubagentVote:
    """Discrete answer submitted by one subagent."""

    agent_id: str
    answer: str
    confidence: float = 1.0
    status: Literal["ok", "error"] = "ok"


@dataclass(frozen=True, slots=True)
class CategoricalConsensus:
    """Outcome of fault-tolerant weighted categorical voting."""

    status: Literal["consensus", "split", "no_valid_votes"]
    winning_answer: str | None
    share: float
    weights_by_answer: dict[str, float]
    ignored_agents: list[str]


@dataclass(frozen=True, slots=True)
class NumericConsensus:
    """Outcome of outlier-resistant numeric aggregation."""

    consensus_value: float
    retained_agents: list[str]
    rejected_outliers: list[str]


def categorical_consensus(
    votes: Sequence[SubagentVote],
    reliability_weights: Mapping[str, float] | None = None,
    *,
    quorum_ratio: float = 0.5,
) -> CategoricalConsensus:
    """Aggregate weighted discrete votes isolating faulty subagents and detecting splits."""
    raise NotImplementedError("Implement weighted categorical consensus with fault isolation.")


def numeric_robust_consensus(
    observations: Sequence[tuple[str, float]],
    *,
    outlier_mad_threshold: float = 3.5,
) -> NumericConsensus:
    """Compute robust consensus resistant to extreme faulty subagent outliers."""
    raise NotImplementedError("Implement median/MAD outlier filtering for numeric subagent estimates.")
