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
    module_name = f"cs480_ps115_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ReasoningSample = mod.ReasoningSample
canonicalize_answer = mod.canonicalize_answer
aggregate_reasoning_paths = mod.aggregate_reasoning_paths
compare_voting_strategies = mod.compare_voting_strategies


def test_canonicalization_merges_surface_variants() -> None:
    assert canonicalize_answer("#### $1,250.00") == "1250"
    assert canonicalize_answer("Final Answer: 1250.0") == "1250"
    assert canonicalize_answer(r"\boxed{1,250}") == "1250"
    assert canonicalize_answer("12.50%") == "12.5%"
    assert canonicalize_answer("-0.00") == "0"
    assert canonicalize_answer('Answer: "  Yes,   indeed. "') == "yes, indeed"


def test_canonical_majority_beats_raw_split_distractor() -> None:
    samples = [
        ReasoningSample(reasoning="step 1..", raw_answer="$1,250.00", logprob_sum=-18.0, token_count=40),
        ReasoningSample(reasoning="step 2..", raw_answer="#### 1250", logprob_sum=-21.0, token_count=45),
        ReasoningSample(reasoning="step 3..", raw_answer="Final Answer: 1250.0", logprob_sum=-19.0, token_count=42),
        ReasoningSample(reasoning="lucky guess A", raw_answer="1300", logprob_sum=-3.0, token_count=6),
        ReasoningSample(reasoning="lucky guess B", raw_answer="1300", logprob_sum=-3.1, token_count=6),
    ]
    comparison = compare_voting_strategies(samples)
    assert comparison["raw_majority"] == "1300"
    assert comparison["majority"] == "1250"
    assert comparison["length_normalized_sum"] == "1250"


def test_unnormalized_prob_exhibits_short_hallucination_bias() -> None:
    # Paper Table 1 insight: short wrong answers have artificially higher exp(sum_logprob)
    samples = [
        ReasoningSample(reasoning="long valid derivation 1", raw_answer="42", logprob_sum=-24.0, token_count=80),
        ReasoningSample(reasoning="long valid derivation 2", raw_answer="42.0", logprob_sum=-24.0, token_count=80),
        ReasoningSample(reasoning="short hallucination", raw_answer="99", logprob_sum=-2.0, token_count=5),
    ]
    comparison = compare_voting_strategies(samples)
    # 2 votes vs 1, and exp(-24/80)=0.7408 * 2 = 1.48 > exp(-2/5)=0.6703 -> majority & length-norm win!
    assert comparison["majority"] == "42"
    assert comparison["length_normalized_sum"] == "42"
    # Meanwhile unnormalized sum picks short wrong answer: exp(-2) >> 2 * exp(-24)
    assert comparison["unnormalized_sum"] == "99"


def test_percent_vs_integer_not_confused() -> None:
    assert canonicalize_answer("50%") == "50%"
    assert canonicalize_answer("50") == "50"
    assert canonicalize_answer("50%") != canonicalize_answer("50")


def test_error_cases() -> None:
    with pytest.raises(ValueError):
        aggregate_reasoning_paths([])
    with pytest.raises(ValueError):
        aggregate_reasoning_paths([ReasoningSample(reasoning="r", raw_answer="1", token_count=0)])
