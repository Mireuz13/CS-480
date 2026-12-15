from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median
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
    if not (0.0 < quorum_ratio <= 1.0):
        raise ValueError("quorum_ratio must be in (0.0, 1.0]")

    rel = reliability_weights or {}
    weights_by_answer: dict[str, float] = defaultdict(float)
    ignored: list[str] = []
    first_seen: dict[str, int] = {}

    for idx, vote in enumerate(votes):
        key = " ".join(vote.answer.strip().lower().split())
        rel_w = float(rel.get(vote.agent_id, 1.0))
        if (
            vote.status != "ok"
            or not key
            or not math.isfinite(vote.confidence)
            or vote.confidence <= 0.0
            or rel_w <= 0.0
        ):
            ignored.append(vote.agent_id)
            continue
        if key not in first_seen:
            first_seen[key] = idx
        weights_by_answer[key] += vote.confidence * rel_w

    total_weight = sum(weights_by_answer.values())
    if total_weight <= 0.0:
        return CategoricalConsensus(
            status="no_valid_votes",
            winning_answer=None,
            share=0.0,
            weights_by_answer={},
            ignored_agents=ignored,
        )

    winner = max(
        weights_by_answer.keys(),
        key=lambda k: (weights_by_answer[k], -first_seen[k], k),
    )
    winner_share = weights_by_answer[winner] / total_weight
    status: Literal["consensus", "split"] = "consensus" if winner_share >= quorum_ratio else "split"
    return CategoricalConsensus(
        status=status,
        winning_answer=winner,
        share=winner_share,
        weights_by_answer=dict(weights_by_answer),
        ignored_agents=ignored,
    )


def numeric_robust_consensus(
    observations: Sequence[tuple[str, float]],
    *,
    outlier_mad_threshold: float = 3.5,
) -> NumericConsensus:
    """Compute robust consensus resistant to extreme faulty subagent outliers."""
    if outlier_mad_threshold <= 0.0:
        raise ValueError("outlier_mad_threshold must be positive")
    valid = [(aid, float(val)) for aid, val in observations if math.isfinite(val)]
    invalid = [aid for aid, val in observations if not math.isfinite(val)]
    if not valid:
        raise ValueError("At least one finite numeric observation is required")

    vals = [val for _, val in valid]
    med = float(median(vals))
    abs_devs = [abs(v - med) for v in vals]
    mad = float(median(abs_devs))

    retained_vals: list[float] = []
    retained_agents: list[str] = []
    rejected_outliers: list[str] = list(invalid)

    for aid, val in valid:
        dev = abs(val - med)
        if mad > 0.0:
            # Modified z-score = 0.6745 * (x - med) / MAD
            modified_z = 0.6745 * dev / mad
            is_outlier = modified_z > outlier_mad_threshold
        else:
            # All clustered points are identical at median; reject points far from med
            scale = max(abs(med) * 0.25, 1e-6)
            is_outlier = dev > scale

        if is_outlier:
            rejected_outliers.append(aid)
        else:
            retained_agents.append(aid)
            retained_vals.append(val)

    final_vals = retained_vals if retained_vals else vals
    final_agents = retained_agents if retained_agents else [aid for aid, _ in valid]
    return NumericConsensus(
        consensus_value=float(median(final_vals)),
        retained_agents=final_agents,
        rejected_outliers=rejected_outliers,
    )
