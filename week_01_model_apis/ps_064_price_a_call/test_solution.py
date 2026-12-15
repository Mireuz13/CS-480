"""Suite determinista pytest para #64: Price a Call.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from decimal import Decimal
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
ModelPricing = mod.ModelPricing
TokenUsage = mod.TokenUsage
CallCostBreakdown = mod.CallCostBreakdown
DEFAULT_PRICING_TABLE = mod.DEFAULT_PRICING_TABLE
normalize_usage = mod.normalize_usage
price_model_call = mod.price_model_call
CostTracker = mod.CostTracker


def test_price_model_call_avoids_double_charging_cached_tokens() -> None:
    custom_table = {
        "custom-reasoner": ModelPricing(
            input_per_1m=Decimal("2.00"),
            cached_input_per_1m=Decimal("0.50"),
            output_per_1m=Decimal("10.00"),
            reasoning_per_1m=Decimal("10.00"),
        )
    }
    usage = TokenUsage(
        input_tokens=500_000,
        cached_input_tokens=400_000,
        output_tokens=10_000,
        reasoning_tokens=40_000,
    )
    breakdown = price_model_call(usage, "custom-reasoner", pricing_table=custom_table)
    assert isinstance(breakdown, CallCostBreakdown)
    assert breakdown.uncached_input_tokens == 100_000
    assert breakdown.cached_input_tokens == 400_000
    assert breakdown.uncached_input_cost == Decimal("0.20")
    assert breakdown.cached_input_cost == Decimal("0.20")
    assert breakdown.output_cost == Decimal("0.10")
    assert breakdown.reasoning_cost == Decimal("0.40")
    assert breakdown.total_cost == Decimal("0.90")
    assert breakdown.cache_savings == Decimal("0.60")


def test_price_model_call_accepts_openai_nested_usage_dict() -> None:
    raw_usage = {
        "prompt_tokens": 10_000,
        "completion_tokens": 400,
        "prompt_tokens_details": {"cached_tokens": 8_000},
        "completion_tokens_details": {"reasoning_tokens": 1_600},
    }
    breakdown = price_model_call(raw_usage, "gpt-4o")
    assert breakdown.uncached_input_tokens == 2_000
    assert breakdown.cached_input_tokens == 8_000
    assert breakdown.output_tokens == 400
    assert breakdown.reasoning_tokens == 1_600
    # 2_000*2.50 + 8_000*1.25 + 400*10.00 + 1_600*10.00 = 5000 + 10000 + 4000 + 16000 = 35000 / 1M
    assert breakdown.total_cost == Decimal("0.035")


def test_decimal_precision_prevents_float_drift_across_many_calls() -> None:
    table = {
        "micro": ModelPricing(
            input_per_1m=Decimal("0.10"),
            cached_input_per_1m=Decimal("0.05"),
            output_per_1m=Decimal("0.20"),
            reasoning_per_1m=Decimal("0.20"),
        )
    }
    tracker = CostTracker(pricing_table=table)
    for _ in range(3000):
        tracker.record(TokenUsage(input_tokens=1000, output_tokens=1000), "micro")

    # Cada llamada: 1000*0.10/1M + 1000*0.20/1M = 0.0001 + 0.0002 = 0.0003 exacto
    assert tracker.call_count == 3000
    assert tracker.total_cost == Decimal("0.9000")
    assert isinstance(tracker.total_cost, Decimal)


def test_hundred_percent_cache_hit_and_zero_usage() -> None:
    full_cache = price_model_call(
        {"input_tokens": 200_000, "cached_input_tokens": 200_000, "output_tokens": 0},
        "claude-3-5-sonnet",
    )
    assert full_cache.uncached_input_tokens == 0
    assert full_cache.uncached_input_cost == Decimal("0")
    assert full_cache.cached_input_cost == Decimal("0.06")
    assert full_cache.cache_savings == Decimal("0.54")

    empty = price_model_call({}, "gpt-4o-mini")
    assert empty.total_cost == Decimal("0")


def test_cost_tracker_multi_model_accumulation_budget_and_reset() -> None:
    tracker = CostTracker(budget_usd=Decimal("0.50"))
    assert tracker.remaining_budget() == Decimal("0.50")
    assert tracker.is_over_budget() is False

    tracker.record({"input_tokens": 100_000, "output_tokens": 10_000}, "gpt-4o")
    # 100k*2.50/1M + 10k*10.00/1M = 0.25 + 0.10 = 0.35
    assert tracker.total_cost == Decimal("0.35")
    assert tracker.remaining_budget() == Decimal("0.15")
    assert tracker.is_over_budget() is False

    tracker.record(
        {"input_tokens": 1_000_000, "cached_input_tokens": 500_000, "output_tokens": 100_000},
        "gpt-4o-mini",
    )
    # 500k*0.15/1M + 500k*0.075/1M + 100k*0.60/1M = 0.075 + 0.0375 + 0.06 = 0.1725
    assert tracker.total_cost == Decimal("0.5225")
    assert tracker.is_over_budget() is True
    assert tracker.remaining_budget() == Decimal("-0.0225")
    assert tracker.cost_by_model() == {
        "gpt-4o": Decimal("0.35"),
        "gpt-4o-mini": Decimal("0.1725"),
    }
    assert tracker.total_uncached_input_tokens == 600_000
    assert tracker.total_cached_input_tokens == 500_000
    assert tracker.total_output_tokens == 110_000
    assert tracker.total_reasoning_tokens == 0
    assert len(tracker.calls) == 2

    tracker.reset()
    assert tracker.call_count == 0
    assert tracker.total_cost == Decimal("0")
    assert tracker.remaining_budget() == Decimal("0.50")
    assert tracker.cost_by_model() == {}


def test_unknown_model_raises_key_error() -> None:
    with pytest.raises(KeyError):
        price_model_call(TokenUsage(input_tokens=10), "nonexistent-model-v9")


@pytest.mark.parametrize(
    "bad_usage",
    [
        {"input_tokens": -1},
        {"input_tokens": 100, "cached_input_tokens": 101},
        {"output_tokens": True},
        {"reasoning_tokens": -5},
    ],
)
def test_invalid_usage_counts_raise_value_error(bad_usage: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        normalize_usage(bad_usage)


def test_invalid_pricing_and_budget_values_raise_value_error() -> None:
    with pytest.raises(ValueError):
        ModelPricing(
            input_per_1m=Decimal("-1.0"),
            cached_input_per_1m=Decimal("0"),
            output_per_1m=Decimal("1.0"),
            reasoning_per_1m=Decimal("1.0"),
        )
    with pytest.raises(ValueError):
        ModelPricing(
            input_per_1m=Decimal("NaN"),
            cached_input_per_1m=Decimal("0"),
            output_per_1m=Decimal("1.0"),
            reasoning_per_1m=Decimal("1.0"),
        )
    with pytest.raises(ValueError):
        CostTracker(budget_usd=Decimal("-0.01"))


def test_default_pricing_table_entries_are_valid() -> None:
    assert "gpt-4o-mini" in DEFAULT_PRICING_TABLE
    assert "gpt-4o" in DEFAULT_PRICING_TABLE
    for name, pricing in DEFAULT_PRICING_TABLE.items():
        assert isinstance(name, str) and name
        assert isinstance(pricing, ModelPricing)
        assert pricing.cached_input_per_1m <= pricing.input_per_1m
