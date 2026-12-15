"""Suite determinista pytest para #66: Sample the Next Token.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import math
import os
import random
import sys
from collections import Counter
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
softmax = mod.softmax
filter_top_k = mod.filter_top_k
filter_top_p = mod.filter_top_p
sample_next_token = mod.sample_next_token


def test_softmax_numerical_stability_extreme_logits() -> None:
    high = softmax([1000.0, 999.0, 990.0])
    assert isinstance(high, list)
    assert math.isclose(sum(high), 1.0, rel_tol=1e-9)
    assert math.isclose(high[0], math.exp(0.0) / (1.0 + math.exp(-1.0) + math.exp(-10.0)), rel_tol=1e-9)

    very_negative = softmax([-1000.0, -1001.0])
    assert math.isclose(sum(very_negative), 1.0, rel_tol=1e-9)
    assert very_negative[0] > very_negative[1] > 0.0


def test_softmax_supports_mapping_and_masked_neg_inf() -> None:
    probs = softmax({"eos": -math.inf, "yes": 2.0, "no": 0.0}, temperature=2.0)
    assert isinstance(probs, dict)
    assert probs["eos"] == 0.0
    expected_yes = math.exp(1.0) / (math.exp(1.0) + 1.0)
    assert math.isclose(probs["yes"], expected_yes, rel_tol=1e-9)
    assert math.isclose(sum(probs.values()), 1.0, rel_tol=1e-9)


def test_greedy_temperature_zero_with_stable_tie_break() -> None:
    assert sample_next_token([1.0, 5.0, 5.0, 2.0], temperature=0.0) == 1
    assert sample_next_token({"beta": 5.0, "alpha": 5.0, "gamma": 1.0}, temperature=0.0) == "beta"
    assert sample_next_token([1000.0, 999.0], temperature=0.0, top_k=1, top_p=0.5) == 0


def test_filter_top_k_zeros_tail_and_renormalizes() -> None:
    probs = filter_top_k([0.1, 0.5, 0.3, 0.1], top_k=2)
    assert probs[0] == 0.0
    assert probs[3] == 0.0
    assert math.isclose(probs[1], 0.5 / 0.8, rel_tol=1e-9)
    assert math.isclose(probs[2], 0.3 / 0.8, rel_tol=1e-9)
    assert math.isclose(sum(probs), 1.0, rel_tol=1e-9)

    tied = filter_top_k({"first": 0.4, "second": 0.4, "low": 0.2}, top_k=1)
    assert tied == {"first": 1.0, "second": 0.0, "low": 0.0}


def test_filter_top_p_keeps_minimal_prefix_and_at_least_one() -> None:
    # Primer token ya supera top_p=0.5 -> conserva exactamente el primero
    single = filter_top_p([0.731, 0.268, 0.001], top_p=0.5)
    assert single == [1.0, 0.0, 0.0]

    # Prefijo mínimo: 0.45 + 0.35 = 0.80 >= 0.75 (descarta 0.20)
    nucleus = filter_top_p({"a": 0.20, "b": 0.45, "c": 0.35}, top_p=0.75)
    assert nucleus["a"] == 0.0
    assert math.isclose(nucleus["b"], 0.45 / 0.80, rel_tol=1e-9)
    assert math.isclose(nucleus["c"], 0.35 / 0.80, rel_tol=1e-9)


def test_deterministic_seeded_sampling_and_distribution() -> None:
    logits = {"rare": -10.0, "common": 3.0, "mid": 1.5}
    seq_a = [sample_next_token(logits, temperature=1.0, rng=random.Random(1234)) for _ in range(25)]
    seq_b = [sample_next_token(logits, temperature=1.0, rng=random.Random(1234)) for _ in range(25)]
    assert seq_a == seq_b

    rng = random.Random(99)
    counts = Counter(
        sample_next_token({"a": 2.0, "b": 1.0, "c": -50.0}, top_k=2, rng=rng) for _ in range(1000)
    )
    assert counts["c"] == 0
    assert counts["a"] > counts["b"]


def test_combined_temperature_top_k_and_top_p_on_sequence() -> None:
    logits = [0.0, 10.0, 9.0, 1.0]
    rng = random.Random(7)
    draws = {sample_next_token(logits, temperature=1.0, top_k=2, top_p=0.95, rng=rng) for _ in range(40)}
    assert draws.issubset({1, 2})
    assert 1 in draws and 2 in draws


def test_invalid_inputs_raise_value_or_type_error() -> None:
    with pytest.raises(ValueError):
        softmax([])
    with pytest.raises(ValueError):
        softmax({})
    with pytest.raises(ValueError):
        softmax([1.0, math.nan])
    with pytest.raises(ValueError):
        softmax([1.0, math.inf])
    with pytest.raises(ValueError):
        softmax([-math.inf, -math.inf])
    with pytest.raises(ValueError):
        softmax([1.0, 2.0], temperature=0.0)
    with pytest.raises(ValueError):
        sample_next_token([1.0, 2.0], temperature=-0.5)
    with pytest.raises(ValueError):
        sample_next_token([1.0, 2.0], top_k=0)
    with pytest.raises(ValueError):
        sample_next_token([1.0, 2.0], top_p=0.0)
    with pytest.raises(ValueError):
        sample_next_token([1.0, 2.0], top_p=1.2)
    with pytest.raises(ValueError):
        filter_top_p([0.5, -0.1], top_p=0.9)
    with pytest.raises(TypeError):
        softmax("not_logits")  # type: ignore[arg-type]
