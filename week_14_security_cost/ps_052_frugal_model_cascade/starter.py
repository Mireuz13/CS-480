from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ModelTierOutput:
    """Response and self-assessed/verified quality signal from one cascade model tier."""

    answer: str
    valid_format: bool = True


@dataclass(frozen=True, slots=True)
class CascadeDecision:
    """Final answer chosen along with cost and escalation telemetry."""

    query: str
    answer: str
    chosen_tier: str
    total_cost_usd: float
    tiers_tried: list[str]
    escalated: bool


class CascadeModelTier(Protocol):
    """Single model tier inside a FrugalGPT cost cascade."""

    name: str
    cost_per_call_usd: float

    def predict(self, query: str) -> ModelTierOutput:
        """Run inference for query at this tier."""
        ...


QualityScorer = Callable[[str, ModelTierOutput], float]


def run_frugal_cascade(
    queries: Sequence[str],
    tiers: Sequence[CascadeModelTier],
    scorer: QualityScorer,
    *,
    confidence_threshold: float = 0.80,
) -> list[CascadeDecision]:
    """NAIVE BASELINE: sends every query straight to the most expensive model tier!"""
    if not tiers:
        raise ValueError("tiers must not be empty")
    most_expensive = max(tiers, key=lambda t: t.cost_per_call_usd)
    decisions: list[CascadeDecision] = []
    for query in queries:
        out = most_expensive.predict(query)
        decisions.append(
            CascadeDecision(
                query=query,
                answer=out.answer,
                chosen_tier=most_expensive.name,
                total_cost_usd=most_expensive.cost_per_call_usd,
                tiers_tried=[most_expensive.name],
                escalated=False,
            )
        )
    return decisions
