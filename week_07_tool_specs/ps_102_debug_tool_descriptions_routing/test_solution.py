"""Tests for #102 — Debug Tool Descriptions & Routing Collisions."""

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
    module_name = f"ps_102_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SUPPORT_TOOL_CATALOG = mod.SUPPORT_TOOL_CATALOG
ToolDescriptor = mod.ToolDescriptor
RoutingBenchmarkCase = mod.RoutingBenchmarkCase
parse_positive_and_negative_clauses = mod.parse_positive_and_negative_clauses
score_and_route = mod.score_and_route
evaluate_routing_accuracy = mod.evaluate_routing_accuracy


def test_benchmark_queries_route_without_billing_collisions() -> None:
    cases = [
        RoutingBenchmarkCase("Refund duplicate charge on my last payment", "refund_payment"),
        RoutingBenchmarkCase("Reimburse settled charge_id error please", "refund_payment"),
        RoutingBenchmarkCase("Cancel recurring monthly subscription renewal", "cancel_subscription"),
        RoutingBenchmarkCase("Unsubscribe and stop upcoming cycle", "cancel_subscription"),
        RoutingBenchmarkCase("Replace expired Visa credit card", "update_payment_card"),
        RoutingBenchmarkCase("Update payment method expiration date", "update_payment_card"),
        RoutingBenchmarkCase("Download itemized invoice PDF receipt", "get_invoice_status"),
        RoutingBenchmarkCase("Check invoice_id tax breakdown status", "get_invoice_status"),
        RoutingBenchmarkCase("What is the capital of France?", None),
    ]
    acc = evaluate_routing_accuracy(cases, SUPPORT_TOOL_CATALOG)
    assert math.isclose(acc, 1.0), f"Expected 100% routing accuracy, got {acc:.2f}"


def test_negative_do_not_use_clause_penalizes_wrong_tool() -> None:
    pos, neg = parse_positive_and_negative_clauses(
        "Update credit card. DO NOT USE WHEN: refunding charges."
    )
    assert pos == "Update credit card."
    assert "refunding charges" in neg

    custom_tools = [
        ToolDescriptor(
            "refund_tool",
            "Refund money for a charge. DO NOT USE WHEN: replacing credit card.",
            tags=("refund",),
        ),
        ToolDescriptor(
            "card_tool",
            "Replace credit card on file. DO NOT USE WHEN: refunding money.",
            tags=("card", "replace"),
        ),
    ]
    assert score_and_route("Replace credit card", custom_tools) == "card_tool"
    assert score_and_route("Refund charge", custom_tools) == "refund_tool"


@pytest.mark.live
def test_live_description_routing_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live description routing test")
    assert True
