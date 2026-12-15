"""Tests for #80 — Adaptive Retrieval Gating (Self-RAG)."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_080_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
GatingSample = mod.GatingSample
compute_retrieve_probability = mod.compute_retrieve_probability
decide_retrieval = mod.decide_retrieval
evaluate_threshold_sweep = mod.evaluate_threshold_sweep
select_best_threshold = mod.select_best_threshold


class _MockGateModel:
    def __init__(self, logits: dict[str, tuple[float, float]]) -> None:
        self._logits = logits

    def retrieve_logits(self, query: str) -> tuple[float, float]:
        return self._logits[query]


def test_compute_retrieve_probability_is_stable_on_extreme_logits() -> None:
    assert math.isclose(compute_retrieve_probability(2.0, 2.0), 0.5)
    assert compute_retrieve_probability(5000.0, -5000.0) == 1.0
    assert compute_retrieve_probability(-5000.0, 5000.0) == 0.0


def test_decide_retrieval_routes_creative_direct_and_factual_retrieve() -> None:
    model = _MockGateModel(
        {
            "Escribe un haiku sobre la lluvia": (-3.0, 0.0),
            "¿Límite de reintentos Billing?": (2.2, 0.0),
            "¿Qué es el código interno X?": (-5.0, 5.0),
        }
    )
    d1 = decide_retrieval("Escribe un haiku sobre la lluvia", model, delta=0.25)
    assert not d1.should_retrieve
    assert d1.route == "direct_generation"
    assert d1.p_retrieve_yes < 0.1

    d2 = decide_retrieval("¿Límite de reintentos Billing?", model, delta=0.25)
    assert d2.should_retrieve
    assert d2.route == "retrieve"

    # Paper 03 Sec 4.3 ALCE mode: require_citations forces delta=0 / retrieval
    d3 = decide_retrieval("¿Qué es el código interno X?", model, delta=0.8, require_citations=True)
    assert d3.effective_delta == 0.0
    assert d3.should_retrieve is True


def test_threshold_sweep_exposes_long_tail_popqa_collapse_at_high_delta() -> None:
    """Paper 03 Fig 3c: raising delta cuts retrieval cost but breaks rare entities."""
    samples = [
        # Common queries already memorized without retrieval
        GatingSample("capital of france", 0.30, False, True, True),
        GatingSample("area of circle", 0.10, False, True, True),
        # Long-tail rare PopQA entities (<100 views/mo): fail without retrieval!
        GatingSample("rare popqa entity 1", 0.65, True, False, True),
        GatingSample("rare popqa entity 2", 0.45, True, False, True),
    ]
    sweep = evaluate_threshold_sweep(samples, [0.2, 0.4, 0.8])
    by_delta = {round(pt.delta, 2): pt for pt in sweep}

    assert math.isclose(by_delta[0.2].rare_entity_accuracy, 1.0)
    assert math.isclose(by_delta[0.4].retrieval_rate, 0.5)
    assert math.isclose(by_delta[0.4].rare_entity_accuracy, 1.0)
    # High delta=0.8 drops rare entity accuracy to 0%!
    assert by_delta[0.8].retrieval_rate == 0.0
    assert by_delta[0.8].rare_entity_accuracy == 0.0

    best = select_best_threshold(sweep, min_overall_accuracy=0.95, min_rare_accuracy=1.0)
    assert best is not None
    assert math.isclose(best.delta, 0.4)

    impossible = select_best_threshold(
        [by_delta[0.8]], min_overall_accuracy=0.9, min_rare_accuracy=0.5
    )
    assert impossible is None


def test_invalid_inputs_raise_value_error() -> None:
    model = _MockGateModel({"q": (0.0, 0.0)})
    with pytest.raises(ValueError):
        compute_retrieve_probability(math.nan, 0.0)
    with pytest.raises(ValueError):
        decide_retrieval("  ", model)
    with pytest.raises(ValueError):
        decide_retrieval("q", model, delta=-0.1)
    with pytest.raises(ValueError):
        evaluate_threshold_sweep([], [0.2])


@pytest.mark.live
def test_live_adaptive_gate_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live gating test")
    assert True
