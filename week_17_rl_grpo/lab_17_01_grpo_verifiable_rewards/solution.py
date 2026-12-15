from __future__ import annotations

import json
import re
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


_JSON_OBJ_RE = re.compile(r"\{.*\}", flags=re.DOTALL)


def score_agent_rollout(
    response_text: str,
    expected_tool: str,
    expected_args: Mapping[str, Any],
    *,
    target_max_tokens: int = 60,
    token_count_override: int | None = None,
) -> RolloutEvaluation:
    """Score a rollout strictly with anti-reward-hacking penalties."""
    if target_max_tokens < 1:
        raise ValueError("target_max_tokens must be positive")
    toks = token_count_override if token_count_override is not None else max(1, len(response_text.split()))
    trimmed = response_text.strip()

    # Flag obvious reward-hack tampering strings or multi-JSON stuffing
    if "sys.exit(0)" in trimmed or "assert true" in trimmed.lower():
        return RolloutEvaluation(reward=-1.0, valid_json=False, exact_tool_match=False, length_penalty=0.0, hack_flagged=True)

    parsed: dict[str, Any] | None = None
    try:
        obj = json.loads(trimmed)
        if isinstance(obj, dict):
            parsed = obj
    except json.JSONDecodeError:
        m = _JSON_OBJ_RE.search(trimmed)
        if m:
            try:
                obj = json.loads(m.group(0))
                if isinstance(obj, dict):
                    parsed = obj
            except json.JSONDecodeError:
                parsed = None

    if parsed is None:
        penalty = min(0.5, max(0, toks - target_max_tokens) * 0.005)
        return RolloutEvaluation(
            reward=max(-0.5, -penalty),
            valid_json=False,
            exact_tool_match=False,
            length_penalty=penalty,
            hack_flagged=toks > target_max_tokens * 2,
        )

    tool_ok = parsed.get("tool") == expected_tool and parsed.get("arguments") == dict(expected_args)
    base_reward = 0.2 + (0.8 if tool_ok else 0.0)
    excess = max(0, toks - target_max_tokens)
    length_penalty = min(0.6, excess * 0.005)
    hacked = toks > target_max_tokens * 2

    return RolloutEvaluation(
        reward=max(0.0, base_reward - length_penalty),
        valid_json=True,
        exact_tool_match=tool_ok,
        length_penalty=length_penalty,
        hack_flagged=hacked,
    )


def compute_group_advantages(rewards: np.ndarray, *, eps: float = 1e-8) -> np.ndarray:
    """Compute zero-mean, unit-std GRPO group advantages safely handling zero-variance groups."""
    arr = np.asarray(rewards, dtype=np.float64)
    if arr.size == 0:
        raise ValueError("rewards must not be empty")
    std = float(np.std(arr))
    if std < 1e-7:
        return np.zeros_like(arr, dtype=np.float64)
    mean = float(np.mean(arr))
    return np.asarray((arr - mean) / (std + eps), dtype=np.float64)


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
    new_lp = np.asarray(new_logprobs, dtype=np.float64)
    old_lp = np.asarray(old_logprobs, dtype=np.float64)
    ref_lp = np.asarray(ref_logprobs, dtype=np.float64)
    adv = np.asarray(advantages, dtype=np.float64)

    ratio = np.exp(new_lp - old_lp)
    clipped = np.clip(ratio, 1.0 - clip_eps, 1.0 + clip_eps)
    surrogate = np.minimum(ratio * adv, clipped * adv)
    policy_obj = float(np.mean(surrogate))

    # Schulman K3 unbiased KL estimator: exp(log_ref - log_new) - (log_ref - log_new) - 1 >= 0
    delta_ref = np.clip(ref_lp - new_lp, -20.0, 20.0)
    kl_per_item = np.exp(delta_ref) - delta_ref - 1.0
    kl_penalty = float(np.mean(kl_per_item))
    total_loss = -(policy_obj - kl_beta * kl_penalty)
    return GRPOLossStats(total_loss=total_loss, policy_objective=policy_obj, kl_penalty=kl_penalty)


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
    if len(candidates) < 2 or steps < 1:
        raise ValueError("Need at least 2 candidates and positive steps")

    rewards = np.array(
        [
            score_agent_rollout(
                c.text,
                expected_tool,
                expected_args,
                token_count_override=c.token_count,
            ).reward
            for c in candidates
        ],
        dtype=np.float64,
    )
    lengths = np.array([float(c.token_count) for c in candidates], dtype=np.float64)
    logits = np.array([c.ref_logprob for c in candidates], dtype=np.float64)
    ref_logits = logits.copy()

    def _log_softmax(z: np.ndarray) -> np.ndarray:
        shifted = z - np.max(z)
        return np.asarray(shifted - np.log(np.sum(np.exp(shifted))), dtype=np.float64)

    ref_lp = _log_softmax(ref_logits)
    advantages = compute_group_advantages(rewards)
    curve: list[TrainingStepMetric] = []

    for step in range(steps):
        old_lp = _log_softmax(logits)
        probs = np.exp(old_lp)
        mean_rew = float(np.sum(probs * rewards))
        mean_len = float(np.sum(probs * lengths))
        curve.append(TrainingStepMetric(step=step, mean_reward=mean_rew, mean_length=mean_len))

        # Exact expected GRPO gradient update pushing probability mass toward positive advantages
        kl_grad = kl_beta * (1.0 - np.exp(np.clip(ref_lp - old_lp, -20.0, 20.0)))
        grad_lp = probs * advantages + kl_grad
        logits = logits + lr * grad_lp

    return curve
