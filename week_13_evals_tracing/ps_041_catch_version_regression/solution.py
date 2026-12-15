from __future__ import annotations

from collections import defaultdict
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
    if not baseline or not candidate:
        raise ValueError("baseline and candidate evaluations must not be empty")

    base_map = {item.case_id: item for item in baseline}
    cand_map = {item.case_id: item for item in candidate}
    if len(base_map) != len(baseline) or len(cand_map) != len(candidate):
        raise ValueError("Duplicate case_id found in evaluation results")
    if set(base_map) != set(cand_map):
        raise ValueError("baseline and candidate must cover the exact same case_ids")

    regressed: list[str] = []
    critical_regressed: list[str] = []
    improved: list[str] = []
    slice_base: dict[str, list[float]] = defaultdict(list)
    slice_cand: dict[str, list[float]] = defaultdict(list)

    for cid in sorted(base_map):
        b = base_map[cid]
        c = cand_map[cid]
        slice_base[b.category].append(b.score)
        slice_cand[b.category].append(c.score)
        if b.passed and not c.passed:
            regressed.append(cid)
            if b.critical or c.critical:
                critical_regressed.append(cid)
        elif not b.passed and c.passed:
            improved.append(cid)

    n = len(base_map)
    base_rate = sum(1 for b in base_map.values() if b.passed) / n
    cand_rate = sum(1 for c in cand_map.values() if c.passed) / n
    base_mean = sum(b.score for b in base_map.values()) / n
    cand_mean = sum(c.score for c in cand_map.values()) / n
    overall_delta = cand_mean - base_mean

    slice_deltas = {
        cat: (sum(slice_cand[cat]) / len(slice_cand[cat])) - (sum(slice_base[cat]) / len(slice_base[cat]))
        for cat in sorted(slice_base)
    }

    reasons: list[str] = []
    if overall_delta < -max_overall_drop - 1e-12:
        reasons.append(f"Overall mean score dropped by {-overall_delta:.3f} (limit {max_overall_drop:.3f})")
    for cat, delta in slice_deltas.items():
        if delta < -max_slice_drop - 1e-12:
            reasons.append(f"Slice {cat!r} dropped by {-delta:.3f} (limit {max_slice_drop:.3f})")
    if block_critical_regressions and critical_regressed:
        reasons.append(f"Critical case regression(s): {', '.join(critical_regressed)}")
    if block_any_flip_regression and regressed:
        reasons.append(f"PASS->FAIL regression(s): {', '.join(regressed)}")

    return RegressionReport(
        gate_passed=len(reasons) == 0,
        baseline_pass_rate=base_rate,
        candidate_pass_rate=cand_rate,
        overall_score_delta=overall_delta,
        regressed_ids=regressed,
        critical_regressed_ids=critical_regressed,
        improved_ids=improved,
        slice_score_deltas=slice_deltas,
        failure_reasons=reasons,
    )
