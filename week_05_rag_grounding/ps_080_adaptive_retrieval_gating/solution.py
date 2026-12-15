"""#80 — Adaptive Retrieval Gating (Self-RAG) reference solution."""

from __future__ import annotations

import math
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


def _validate_unit_float(value: float, name: str) -> float:
    if isinstance(value, bool) or not math.isfinite(value) or not (0.0 <= value <= 1.0):
        raise ValueError(f"{name} must be finite and in [0.0, 1.0], got {value!r}")
    return float(value)


def compute_retrieve_probability(logit_yes: float, logit_no: float) -> float:
    """Compute numerically stable two-class softmax p(Retrieve=yes)."""
    for val, name in ((logit_yes, "logit_yes"), (logit_no, "logit_no")):
        if isinstance(val, bool) or not math.isfinite(val):
            raise ValueError(f"{name} must be a finite float, got {val!r}")
    diff = float(logit_yes) - float(logit_no)
    if diff >= 0.0:
        return 1.0 / (1.0 + math.exp(-diff))
    exp_diff = math.exp(diff)
    return exp_diff / (1.0 + exp_diff)


def decide_retrieval(
    query: str,
    gate_model: RetrievalGateModelProtocol,
    *,
    delta: float = 0.2,
    require_citations: bool = False,
) -> GateDecision:
    """Decide whether to trigger external retrieval for ``query``."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    _validate_unit_float(delta, "delta")

    cleaned = query.strip()
    logit_yes, logit_no = gate_model.retrieve_logits(cleaned)
    p_yes = compute_retrieve_probability(logit_yes, logit_no)
    effective_delta = 0.0 if require_citations else float(delta)
    should_retrieve = True if require_citations else (p_yes > effective_delta)
    return GateDecision(
        query=cleaned,
        p_retrieve_yes=p_yes,
        effective_delta=effective_delta,
        should_retrieve=should_retrieve,
        route="retrieve" if should_retrieve else "direct_generation",
    )


def evaluate_threshold_sweep(
    samples: Sequence[GatingSample],
    deltas: Sequence[float],
) -> list[ThresholdMetrics]:
    """Evaluate retrieval rate, overall accuracy, and rare-entity accuracy per delta."""
    if not samples:
        raise ValueError("samples must not be empty")
    if not deltas:
        raise ValueError("deltas must not be empty")

    for s in samples:
        _validate_unit_float(s.p_retrieve_yes, "sample.p_retrieve_yes")

    rare_samples = [s for s in samples if s.is_rare_entity]
    results: list[ThresholdMetrics] = []
    for raw_d in deltas:
        d = _validate_unit_float(raw_d, "delta")
        retrieved_count = 0
        correct_count = 0
        rare_correct = 0
        for s in samples:
            do_ret = s.p_retrieve_yes > d
            if do_ret:
                retrieved_count += 1
                is_ok = s.correct_with_retrieval
            else:
                is_ok = s.correct_without_retrieval
            if is_ok:
                correct_count += 1
                if s.is_rare_entity:
                    rare_correct += 1
        n = len(samples)
        rare_acc = (rare_correct / len(rare_samples)) if rare_samples else (correct_count / n)
        results.append(
            ThresholdMetrics(
                delta=d,
                retrieval_rate=retrieved_count / n,
                overall_accuracy=correct_count / n,
                rare_entity_accuracy=rare_acc,
            )
        )
    return results


def select_best_threshold(
    sweep: Sequence[ThresholdMetrics],
    *,
    min_overall_accuracy: float,
    min_rare_accuracy: float,
) -> ThresholdMetrics | None:
    """Choose the highest delta satisfying both overall and rare-entity accuracy floors."""
    _validate_unit_float(min_overall_accuracy, "min_overall_accuracy")
    _validate_unit_float(min_rare_accuracy, "min_rare_accuracy")
    eligible = [
        pt
        for pt in sweep
        if pt.overall_accuracy >= min_overall_accuracy
        and pt.rare_entity_accuracy >= min_rare_accuracy
    ]
    if not eligible:
        return None
    eligible.sort(key=lambda pt: (-pt.delta, -pt.rare_entity_accuracy, -pt.overall_accuracy))
    return eligible[0]
