"""Tests for #49 — Dollar Budget Loop Guard."""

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
    module_name = f"ps_049_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
PricingRates = mod.PricingRates
TurnUsage = mod.TurnUsage
BudgetedStepResponse = mod.BudgetedStepResponse
compute_usage_cost_usd = mod.compute_usage_cost_usd
run_with_dollar_budget = mod.run_with_dollar_budget


class _MeteredMockModel:
    def __init__(
        self,
        estimates: list[tuple[int, int, int]],
        responses: list[BudgetedStepResponse],
    ) -> None:
        self._estimates = estimates
        self._responses = responses
        self.executed_steps: list[int] = []

    def estimate_next_turn(self, step: int) -> tuple[int, int, int]:
        return self._estimates[step - 1]

    def execute_turn(self, step: int) -> BudgetedStepResponse:
        self.executed_steps.append(step)
        return self._responses[step - 1]


def test_preflight_guard_stops_before_exceeding_dollar_budget_matches_slide5() -> None:
    """Slide 5 sanity check: budget=0.050, turn 1 spent 0.036, turn 2 est=0.018 -> stop preflight!"""
    rates = PricingRates(
        input_per_1m_usd=10.0,
        cached_input_per_1m_usd=1.0,
        output_per_1m_usd=20.0,
    )
    # Est 1: 1000 in, 0 cached, 500 out = $0.01 + $0.01 = $0.02 <= $0.050
    # Actual 1: 1600 in, 0 cached, 1000 out = $0.016 + $0.020 = $0.036
    # Est 2: 1000 in, 0 cached, 400 out = $0.010 + $0.008 = $0.018 -> 0.036 + 0.018 = 0.054 > 0.050!
    model = _MeteredMockModel(
        estimates=[(1000, 0, 500), (1000, 0, 400)],
        responses=[
            BudgetedStepResponse(False, "working...", TurnUsage(1600, 0, 1000)),
            BudgetedStepResponse(True, "should not run", TurnUsage(1000, 0, 400)),
        ],
    )
    res = run_with_dollar_budget(model, rates, max_budget_usd=0.050, max_steps=5)
    assert res.terminated_reason == "budget_exceeded_preflight"
    assert res.steps_executed == 1
    assert model.executed_steps == [1]
    assert math.isclose(res.total_spent_usd, 0.036, rel_tol=1e-9)
    assert res.total_spent_usd <= 0.050


def test_cached_discount_and_zero_budget_step_zero_cutoff() -> None:
    rates = PricingRates(10.0, 1.0, 20.0, tool_call_usd=0.005)
    cost = compute_usage_cost_usd(TurnUsage(1_000_000, 800_000, 500_000, tool_calls=2), rates)
    # 200k uncached ($2) + 800k cached ($0.8) + 500k output ($10) + 2 tools ($0.01) = $12.81
    assert math.isclose(cost, 12.81, rel_tol=1e-9)

    model = _MeteredMockModel([(2000, 0, 500)], [BudgetedStepResponse(True, "x", TurnUsage(10, 0, 10))])
    stopped = run_with_dollar_budget(model, rates, max_budget_usd=0.001)
    assert stopped.terminated_reason == "budget_exceeded_preflight"
    assert stopped.steps_executed == 0
    assert stopped.total_spent_usd == 0.0


def test_invalid_usage_raises_value_error() -> None:
    rates = PricingRates(1.0, 0.1, 2.0)
    with pytest.raises(ValueError):
        compute_usage_cost_usd(TurnUsage(100, 200, 10), rates)  # cached > input!
    with pytest.raises(ValueError):
        compute_usage_cost_usd(TurnUsage(-1, 0, 0), rates)


@pytest.mark.live
def test_live_budget_guard_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live budget test")
    assert True
