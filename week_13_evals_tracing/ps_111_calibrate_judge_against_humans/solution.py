from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BinaryCalibrationMetrics:
    """Alignment metrics between binary human ground truth and thresholded judge."""

    raw_agreement: float
    kappa: float
    fail_precision: float
    fail_recall: float
    judge_pass_rate: float
    human_pass_rate: float


@dataclass(frozen=True, slots=True)
class ScaleCalibrationMetrics:
    """Continuous Likert calibration statistics against human scores."""

    mean_bias: float
    mae: float
    pearson_r: float


def _validate_paired(a: Sequence[object], b: Sequence[object]) -> None:
    if not a or len(a) != len(b):
        raise ValueError("Paired label/score sequences must be non-empty and equal length")


def cohens_kappa(human_labels: Sequence[bool | str], judge_labels: Sequence[bool | str]) -> float:
    """Compute Cohen's kappa agreement adjusted for chance."""
    _validate_paired(human_labels, judge_labels)
    n = len(human_labels)
    p_o = sum(1 for h, j in zip(human_labels, judge_labels, strict=True) if h == j) / n

    h_counts = Counter(human_labels)
    j_counts = Counter(judge_labels)
    categories = set(h_counts) | set(j_counts)
    p_e = sum((h_counts[c] / n) * (j_counts[c] / n) for c in categories)

    denom = 1.0 - p_e
    if math.isclose(denom, 0.0, abs_tol=1e-12):
        return 1.0 if math.isclose(p_o, 1.0, abs_tol=1e-12) else 0.0
    return (p_o - p_e) / denom


def calibrate_binary_judge(
    human_pass: Sequence[bool],
    judge_scores: Sequence[float],
    *,
    threshold: float = 4.0,
) -> BinaryCalibrationMetrics:
    """Evaluate thresholded LLM judge predictions against human pass/fail judgments."""
    _validate_paired(human_pass, judge_scores)
    n = len(human_pass)
    judge_pred = [float(s) >= threshold for s in judge_scores]
    raw_agreement = sum(1 for h, j in zip(human_pass, judge_pred, strict=True) if h == j) / n
    kappa = cohens_kappa(list(human_pass), judge_pred)

    # Critical "Fail" (False) detection accuracy
    tp_fail = sum(1 for h, j in zip(human_pass, judge_pred, strict=True) if not h and not j)
    pred_fail = sum(1 for j in judge_pred if not j)
    actual_fail = sum(1 for h in human_pass if not h)

    fail_precision = tp_fail / pred_fail if pred_fail > 0 else 0.0
    fail_recall = tp_fail / actual_fail if actual_fail > 0 else 1.0

    return BinaryCalibrationMetrics(
        raw_agreement=raw_agreement,
        kappa=kappa,
        fail_precision=fail_precision,
        fail_recall=fail_recall,
        judge_pass_rate=sum(1 for j in judge_pred if j) / n,
        human_pass_rate=sum(1 for h in human_pass if h) / n,
    )


def find_optimal_threshold(
    human_pass: Sequence[bool],
    judge_scores: Sequence[float],
    *,
    candidates: Sequence[float] | None = None,
) -> tuple[float, float]:
    """Select decision threshold maximizing Cohen's kappa against human labels."""
    _validate_paired(human_pass, judge_scores)
    pool = sorted(set(float(c) for c in candidates)) if candidates is not None else sorted(set(float(s) for s in judge_scores))
    if not pool:
        raise ValueError("Candidate thresholds must not be empty")

    best_thr = pool[0]
    best_key = (-2.0, -1.0)
    for thr in pool:
        metrics = calibrate_binary_judge(human_pass, judge_scores, threshold=thr)
        score_key = (metrics.kappa, metrics.raw_agreement)
        if score_key > best_key:
            best_key = score_key
            best_thr = thr
    return (best_thr, best_key[0])


def compute_scale_calibration(
    human_scores: Sequence[float],
    judge_scores: Sequence[float],
) -> ScaleCalibrationMetrics:
    """Measure systematic leniency/harshness bias, MAE, and Pearson correlation."""
    _validate_paired(human_scores, judge_scores)
    n = len(human_scores)
    diffs = [float(j) - float(h) for h, j in zip(human_scores, judge_scores, strict=True)]
    mean_bias = sum(diffs) / n
    mae = sum(abs(d) for d in diffs) / n

    mean_h = sum(float(h) for h in human_scores) / n
    mean_j = sum(float(j) for j in judge_scores) / n
    num = sum((float(h) - mean_h) * (float(j) - mean_j) for h, j in zip(human_scores, judge_scores, strict=True))
    var_h = sum((float(h) - mean_h) ** 2 for h in human_scores)
    var_j = sum((float(j) - mean_j) ** 2 for j in judge_scores)
    denom = math.sqrt(var_h * var_j)
    pearson_r = num / denom if denom > 1e-12 else 0.0
    return ScaleCalibrationMetrics(mean_bias=mean_bias, mae=mae, pearson_r=pearson_r)
