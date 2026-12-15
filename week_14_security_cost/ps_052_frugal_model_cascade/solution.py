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
    """FrugalGPT cascade: probe tiers cheapest-first and escalate only when score < threshold."""
    if not tiers:
        raise ValueError("tiers must not be empty")
    if not (0.0 <= confidence_threshold <= 1.0):
        raise ValueError("confidence_threshold must be in [0.0, 1.0]")

    ordered_tiers = sorted(tiers, key=lambda t: t.cost_per_call_usd)
    decisions: list[CascadeDecision] = []

    for query in queries:
        tried: list[str] = []
        spent = 0.0
        best_score = -1.0
        best_out: ModelTierOutput | None = None
        best_tier_name = ordered_tiers[0].name

        for idx, tier in enumerate(ordered_tiers):
            out = tier.predict(query)
            tried.append(tier.name)
            spent += tier.cost_per_call_usd
            score = scorer(query, out) if out.valid_format else 0.0

            if score >= best_score:
                best_score = score
                best_out = out
                best_tier_name = tier.name

            is_last = idx == len(ordered_tiers) - 1
            if (out.valid_format and score >= confidence_threshold) or is_last:
                chosen_answer = out.answer if out.valid_format else (best_out.answer if best_out else out.answer)
                chosen_name = tier.name if out.valid_format else best_tier_name
                decisions.append(
                    CascadeDecision(
                        query=query,
                        answer=chosen_answer,
                        chosen_tier=chosen_name,
                        total_cost_usd=spent,
                        tiers_tried=tried,
                        escalated=idx > 0,
                    )
                )
                break

    return decisions
