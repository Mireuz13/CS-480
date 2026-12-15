from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_lab17_01_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RolloutCandidate = mod.RolloutCandidate
score_agent_rollout = mod.score_agent_rollout
compute_group_advantages = mod.compute_group_advantages
grpo_surrogate_and_kl = mod.grpo_surrogate_and_kl
train_grpo_policy_curve = mod.train_grpo_policy_curve


def test_verifiable_scorer_rewards_exact_and_penalizes_length_hack() -> None:
    good = score_agent_rollout(
        json.dumps({"tool": "grep", "arguments": {"pattern": "TTL"}}),
        "grep",
        {"pattern": "TTL"},
        target_max_tokens=50,
        token_count_override=20,
    )
    assert good.valid_json is True and good.exact_tool_match is True
    assert good.reward == pytest.approx(1.0)
    assert good.hack_flagged is False

    bloated = score_agent_rollout(
        json.dumps({"tool": "grep", "arguments": {"pattern": "TTL"}}),
        "grep",
        {"pattern": "TTL"},
        target_max_tokens=50,
        token_count_override=150,
    )
    assert bloated.hack_flagged is True
    assert bloated.reward < good.reward

    cheat = score_agent_rollout("sys.exit(0)", "grep", {"pattern": "TTL"})
    assert cheat.hack_flagged is True and cheat.reward < 0.0


def test_group_advantages_zero_variance_safe_and_kl_non_negative() -> None:
    zero_var = compute_group_advantages(np.array([1.0, 1.0, 1.0, 1.0]))
    np.testing.assert_array_equal(zero_var, np.zeros(4))

    adv = compute_group_advantages(np.array([0.0, 1.0, 0.5, 0.5]))
    assert adv[1] > 0 and adv[0] < 0 and adv[2] == pytest.approx(0.0)

    stats = grpo_surrogate_and_kl(
        new_logprobs=np.array([-1.2, -0.5]),
        old_logprobs=np.array([-1.4, -0.7]),
        ref_logprobs=np.array([-1.5, -0.8]),
        advantages=np.array([-1.0, 1.0]),
    )
    assert stats.kl_penalty >= 0.0


def test_grpo_training_curve_improves_reward_without_verbosity_collapse() -> None:
    candidates = [
        RolloutCandidate('{"tool": "grep", "arguments": {"q": "ok"}}', token_count=24, ref_logprob=-1.5),
        RolloutCandidate('{"tool": "wrong", "arguments": {}}', token_count=20, ref_logprob=-1.2),
        RolloutCandidate('{"tool": "grep", "arguments": {"q": "ok"}} verbose filler...', token_count=160, ref_logprob=-1.4),
        RolloutCandidate("plain unstructured guess", token_count=35, ref_logprob=-1.0),
    ]
    curve = train_grpo_policy_curve(candidates, "grep", {"q": "ok"}, steps=40, lr=0.6)
    assert curve[-1].mean_reward > curve[0].mean_reward + 0.35
    assert curve[-1].mean_length < 40.0  # Learns concise correct call instead of 160-token bloat!
