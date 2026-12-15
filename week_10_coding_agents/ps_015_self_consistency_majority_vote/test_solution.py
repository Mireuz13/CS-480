from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps015_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SampleCandidate = mod.SampleCandidate
MockConsistencyModel = mod.MockConsistencyModel
compute_length_normalized_prob = mod.compute_length_normalized_prob
normalize_vote_key = mod.normalize_vote_key
self_consistency_vote = mod.self_consistency_vote


def test_majority_wins_over_scattered_errors() -> None:
    client = MockConsistencyModel([
        SampleCandidate(answer="42", reasoning="path A", token_count=20, sum_logprob=-10.0),
        SampleCandidate(answer="17", reasoning="wrong A", token_count=12, sum_logprob=-7.0),
        SampleCandidate(answer="42.", reasoning="path B", token_count=24, sum_logprob=-12.0),
        SampleCandidate(answer="99", reasoning="wrong B", token_count=15, sum_logprob=-8.0),
        SampleCandidate(answer=' "42" ', reasoning="path C", token_count=18, sum_logprob=-9.0),
    ])
    res = self_consistency_vote("What is 6*7?", client, num_samples=5, temperature=0.7)
    assert res.winning_answer == "42"
    assert res.vote_counts["42"] == 3
    assert res.total_samples == 5
    assert res.consensus_ratio == pytest.approx(0.6)
    assert len(res.selected_reasonings) == 3
    assert [call[2] for call in client.calls] == [0, 1, 2, 3, 4]


def test_tie_breaks_by_length_normalized_probability_then_first_seen() -> None:
    client = MockConsistencyModel([
        SampleCandidate(answer="alpha", reasoning="r1", token_count=10, sum_logprob=-8.0),
        SampleCandidate(answer="beta", reasoning="r2", token_count=10, sum_logprob=-2.0),
    ])
    res = self_consistency_vote("Pick winner", client, num_samples=2, temperature=0.5)
    assert res.winning_answer == "beta"

    client_no_lp = MockConsistencyModel([
        SampleCandidate(answer="first", reasoning="r1"),
        SampleCandidate(answer="second", reasoning="r2"),
    ])
    res2 = self_consistency_vote("Pick winner", client_no_lp, num_samples=2)
    assert res2.winning_answer == "first"


def test_early_stop_quorum_saves_extra_samples() -> None:
    client = MockConsistencyModel([
        SampleCandidate(answer="yes", reasoning="1"),
        SampleCandidate(answer="no", reasoning="2"),
        SampleCandidate(answer="Yes.", reasoning="3"),
        SampleCandidate(answer="YES", reasoning="4"),
        SampleCandidate(answer="no", reasoning="5"),
    ])
    res = self_consistency_vote("Proceed?", client, num_samples=5, early_stop_quorum=3)
    assert res.winning_answer == "yes"
    assert res.total_samples == 4
    assert len(client.calls) == 4


def test_length_normalized_prob_matches_eq1() -> None:
    val = compute_length_normalized_prob(-10.0, 20)
    assert val == pytest.approx(math.exp(-0.5))
    with pytest.raises(ValueError):
        compute_length_normalized_prob(-1.0, 0)


def test_validation_and_empty_answer_handling() -> None:
    client = MockConsistencyModel([SampleCandidate(answer="   ", reasoning="blank")])
    with pytest.raises(ValueError):
        self_consistency_vote("x", client, num_samples=0)
    with pytest.raises(ValueError):
        self_consistency_vote("x", client, temperature=2.5)
    with pytest.raises(ValueError):
        self_consistency_vote("x", client, num_samples=1)


def test_normalize_vote_key_preserves_meaning() -> None:
    assert normalize_vote_key('  "North   Dakota." ') == "north dakota"
    assert normalize_vote_key("1250.") == "1250"


@pytest.mark.live
def test_live_api_sampling_if_key_present() -> None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        pytest.skip("OPENAI_API_KEY not set for live sampling test")
    pytest.importorskip("httpx")
    assert api_key != ""
