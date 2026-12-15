from __future__ import annotations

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


def cohens_kappa(human_labels: Sequence[bool | str], judge_labels: Sequence[bool | str]) -> float:
    """Compute Cohen's kappa agreement adjusted for chance."""
    raise NotImplementedError("Implement Cohen's kappa with chance-level adjustment.")


def calibrate_binary_judge(
    human_pass: Sequence[bool],
    judge_scores: Sequence[float],
    *,
    threshold: float = 4.0,
) -> BinaryCalibrationMetrics:
    """Evaluate thresholded LLM judge predictions against human pass/fail judgments."""
    raise NotImplementedError("Implement binary judge calibration metrics.")


def find_optimal_threshold(
    human_pass: Sequence[bool],
    judge_scores: Sequence[float],
    *,
    candidates: Sequence[float] | None = None,
) -> tuple[float, float]:
    """Select decision threshold maximizing Cohen's kappa against human labels."""
    raise NotImplementedError("Implement calibrated threshold optimizer.")


def compute_scale_calibration(
    human_scores: Sequence[float],
    judge_scores: Sequence[float],
) -> ScaleCalibrationMetrics:
    """Measure systematic leniency/harshness bias, MAE, and Pearson correlation."""
    raise NotImplementedError("Implement continuous judge scale calibration.")
