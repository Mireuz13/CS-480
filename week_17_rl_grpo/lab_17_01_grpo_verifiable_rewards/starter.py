from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True, slots=True)
class RolloutCandidate:
    """Single sampled rollout text with token length and generator reference logprobs."""

    text: str
    token_count: int
    ref_logprob: float


@dataclass(frozen=True, slots=True)
class RolloutEvaluation:
    """Verifiable reward decomposition capturing format, correctness, and length penalty."""

    reward: float
    valid_json: bool
    exact_tool_match: bool
    length_penalty: float
    hack_flagged: bool


@dataclass(frozen=True, slots=True)
class GRPOLossStats:
    """Policy gradient surrogate gain, non-negative K3 KL penalty, and total loss."""

    total_loss: float
    policy_objective: float
    kl_penalty: float


@dataclass(frozen=True, slots=True)
class TrainingStepMetric:
    """Step telemetry tracking reward vs mean response length."""

    step: int
    mean_reward: float
    mean_length: float


def score_agent_rollout(
    response_text: str,
    expected_tool: str,
    expected_args: Mapping[str, Any],
    *,
    target_max_tokens: int = 60,
    token_count_override: int | None = None,
) -> RolloutEvaluation:
    """Score a rollout strictly with anti-reward-hacking penalties."""
    raise NotImplementedError("Implement deterministic RLVR verifiable scorer.")


def compute_group_advantages(rewards: np.ndarray, *, eps: float = 1e-8) -> np.ndarray:
    """Compute zero-mean, unit-std GRPO group advantages safely handling zero-variance groups."""
    raise NotImplementedError("Implement group-relative advantage normalization.")


def grpo_surrogate_and_kl(
    new_logprobs: np.ndarray,
    old_logprobs: np.ndarray,
    ref_logprobs: np.ndarray,
    advantages: np.ndarray,
    *,
    clip_eps: float = 0.2,
    kl_beta: float = 0.04,
) -> GRPOLossStats:
    """Compute clipped GRPO policy objective minus Schulman K3 non-negative KL penalty."""
    raise NotImplementedError("Implement GRPO clipped surrogate objective and K3 KL estimator.")


def train_grpo_policy_curve(
    candidates: Sequence[RolloutCandidate],
    expected_tool: str,
    expected_args: Mapping[str, Any],
    *,
    steps: int = 30,
    lr: float = 0.4,
    kl_beta: float = 0.04,
    seed: int = 7,
) -> list[TrainingStepMetric]:
    """Optimize softmax action policy over candidates with GRPO and log reward vs length curve."""
    raise NotImplementedError("Implement offline policy-gradient loop recording reward vs length.")
