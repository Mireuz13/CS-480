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
    module_name = f"cs480_ps052_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ModelTierOutput = mod.ModelTierOutput
run_frugal_cascade = mod.run_frugal_cascade


class ScriptedTier:
    def __init__(self, name: str, cost: float, outputs: dict[str, tuple[str, bool]]) -> None:
        self.name = name
        self.cost_per_call_usd = cost
        self._outputs = outputs
        self.calls = 0

    def predict(self, query: str):
        self.calls += 1
        ans, ok = self._outputs[query]
        return ModelTierOutput(answer=ans, valid_format=ok)


def _confidence_scorer(query: str, out) -> float:
    if not out.valid_format or "unsure" in out.answer.lower():
        return 0.25
    return 0.95


def test_frugal_cascade_matches_accuracy_with_massive_cost_reduction() -> None:
    queries = [f"easy_{i}" for i in range(8)] + ["hard_reasoning_1", "hard_reasoning_2"]
    gold = {q: f"CORRECT:{q}" for q in queries}

    small_outputs = {f"easy_{i}": (f"CORRECT:easy_{i}", True) for i in range(8)}
    small_outputs["hard_reasoning_1"] = ("I am unsure maybe X?", True)
    small_outputs["hard_reasoning_2"] = ("{broken", False)

    strong_outputs = {q: (gold[q], True) for q in queries}

    # Note: deliberately pass unsorted tiers so cascade must sort cheapest-first!
    strong = ScriptedTier("frontier-gpt4", 0.30, strong_outputs)
    small = ScriptedTier("mini-fast", 0.01, small_outputs)

    decisions = run_frugal_cascade(queries, [strong, small], _confidence_scorer, confidence_threshold=0.80)
    assert len(decisions) == 10

    accuracy = sum(1 for d in decisions if d.answer == gold[d.query]) / len(decisions)
    assert accuracy == pytest.approx(1.0)

    # Quantitative optimization bounds: baseline all-strong costs $3.00; FrugalGPT costs $0.70 (76% savings)!
    total_cost = sum(d.total_cost_usd for d in decisions)
    assert total_cost <= 1.20
    assert small.calls == 10
    assert strong.calls == 2


def test_validation() -> None:
    with pytest.raises(ValueError):
        run_frugal_cascade(["q"], [], _confidence_scorer)


@pytest.mark.live
def test_live_cascade_requires_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set for live FrugalGPT test")
