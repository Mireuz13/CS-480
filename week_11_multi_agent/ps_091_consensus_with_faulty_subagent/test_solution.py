from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps091_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SubagentVote = mod.SubagentVote
categorical_consensus = mod.categorical_consensus
numeric_robust_consensus = mod.numeric_robust_consensus


def test_categorical_consensus_ignores_faulty_and_respects_reliability() -> None:
    votes = [
        SubagentVote("a_broken", "", confidence=1.0, status="error"),
        SubagentVote("a_corrupt", "hallucination", confidence=float("nan"), status="ok"),
        SubagentVote("a_noisy", "rollback_wrong", confidence=0.9, status="ok"),
        SubagentVote("a_senior_1", "restart_pool", confidence=0.8, status="ok"),
        SubagentVote("a_senior_2", "  Restart_Pool ", confidence=0.9, status="ok"),
    ]
    weights = {"a_noisy": 0.4, "a_senior_1": 1.5, "a_senior_2": 1.5}
    res = categorical_consensus(votes, reliability_weights=weights, quorum_ratio=0.6)
    assert res.status == "consensus"
    assert res.winning_answer == "restart_pool"
    assert res.ignored_agents == ["a_broken", "a_corrupt"]
    assert res.share > 0.85


def test_split_decision_reported_honestly_below_quorum() -> None:
    votes = [
        SubagentVote("a1", "opt_a", 1.0),
        SubagentVote("a2", "opt_b", 0.9),
        SubagentVote("a3", "opt_c", 0.8),
    ]
    res = categorical_consensus(votes, quorum_ratio=0.55)
    assert res.status == "split"
    assert res.winning_answer == "opt_a"


def test_numeric_robust_consensus_rejects_extreme_faulty_outlier() -> None:
    observations = [
        ("w1", 120.0),
        ("w2", 122.0),
        ("w3", 125.0),
        ("w4", 123.0),
        ("w_faulty", 999999.0),
        ("w_nan", float("nan")),
    ]
    res = numeric_robust_consensus(observations)
    assert 120.0 <= res.consensus_value <= 125.0
    assert "w_faulty" in res.rejected_outliers
    assert "w_nan" in res.rejected_outliers
    assert set(res.retained_agents) == {"w1", "w2", "w3", "w4"}


def test_empty_and_validation() -> None:
    no_votes = categorical_consensus([SubagentVote("a1", "", 1.0, "error")])
    assert no_votes.status == "no_valid_votes"
    with pytest.raises(ValueError):
        numeric_robust_consensus([("bad", float("inf"))])
