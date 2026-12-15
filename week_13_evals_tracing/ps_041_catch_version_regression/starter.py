from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvalOutcome:
    """Single case evaluation result for a model/prompt version."""

    case_id: str
    category: str
    score: float
    passed: bool
    critical: bool = False


@dataclass(frozen=True, slots=True)
class RegressionReport:
    """Version comparison verdict capturing net deltas and masked flip regressions."""

    gate_passed: bool
    baseline_pass_rate: float
    candidate_pass_rate: float
    overall_score_delta: float
    regressed_ids: list[str]
    critical_regressed_ids: list[str]
    improved_ids: list[str]
    slice_score_deltas: dict[str, float]
    failure_reasons: list[str]


def compare_eval_versions(
    baseline: Sequence[EvalOutcome],
    candidate: Sequence[EvalOutcome],
    *,
    max_overall_drop: float = 0.02,
    max_slice_drop: float = 0.05,
    block_critical_regressions: bool = True,
    block_any_flip_regression: bool = False,
) -> RegressionReport:
    """Compare baseline vs candidate eval runs catching net drops, slice drops, and PASS->FAIL flips."""
    raise NotImplementedError("Implement regression comparator across overall, slice, and case flips.")
