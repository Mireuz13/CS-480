"""#80 — Adaptive Retrieval Gating (Self-RAG Retrieve=yes/no)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

RouteChoice = Literal["retrieve", "direct_generation"]


class RetrievalGateModelProtocol(Protocol):
    """Protocol for offline/live Retrieve=yes/no scoring."""

    def retrieve_logits(self, query: str) -> tuple[float, float]:
        """Return ``(logit_yes, logit_no)`` for retrieving external context."""
        ...


@dataclass(frozen=True, slots=True)
class GateDecision:
    """Routing decision for a single query."""

    query: str
    p_retrieve_yes: float
    effective_delta: float
    should_retrieve: bool
    route: RouteChoice


@dataclass(frozen=True, slots=True)
class GatingSample:
    """Evaluation sample comparing direct vs retrieved correctness across entity rarity."""

    query: str
    p_retrieve_yes: float
    is_rare_entity: bool
    correct_without_retrieval: bool
    correct_with_retrieval: bool


@dataclass(frozen=True, slots=True)
class ThresholdMetrics:
    """Operating point metrics for a given threshold delta."""

    delta: float
    retrieval_rate: float
    overall_accuracy: float
    rare_entity_accuracy: float


def compute_retrieve_probability(logit_yes: float, logit_no: float) -> float:
    """Compute numerically stable two-class softmax p(Retrieve=yes)."""
    raise NotImplementedError("Implement numerically stable two-class softmax.")


def decide_retrieval(
    query: str,
    gate_model: RetrievalGateModelProtocol,
    *,
    delta: float = 0.2,
    require_citations: bool = False,
) -> GateDecision:
    """Decide whether to trigger external retrieval for ``query``."""
    raise NotImplementedError("Implement adaptive retrieval threshold decision.")


def evaluate_threshold_sweep(
    samples: Sequence[GatingSample],
    deltas: Sequence[float],
) -> list[ThresholdMetrics]:
    """Evaluate retrieval rate, overall accuracy, and rare-entity accuracy per delta."""
    raise NotImplementedError("Implement threshold sweep cost/accuracy evaluation.")


def select_best_threshold(
    sweep: Sequence[ThresholdMetrics],
    *,
    min_overall_accuracy: float,
    min_rare_accuracy: float,
) -> ThresholdMetrics | None:
    """Choose the highest delta satisfying both overall and rare-entity accuracy floors."""
    raise NotImplementedError("Implement safe threshold selection protecting long-tail queries.")
