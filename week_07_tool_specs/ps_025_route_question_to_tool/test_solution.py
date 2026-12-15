"""Tests for #25 — Calibrated Question-to-Tool Router."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_025_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolRouteSpec = mod.ToolRouteSpec
ToolScore = mod.ToolScore
route_question_to_tool = mod.route_question_to_tool


class _MockScorer:
    def __init__(self, table: dict[str, list[ToolScore]]) -> None:
        self._table = table

    def score_tools(
        self, query: str, candidates: Sequence[ToolRouteSpec]
    ) -> Sequence[ToolScore]:
        return self._table.get(query, [])


def _tools() -> list[ToolRouteSpec]:
    return [
        ToolRouteSpec("lookup_invoice", "Fetch billing invoice by ID"),
        ToolRouteSpec("issue_refund", "Issue refund for charge_id"),
        ToolRouteSpec("reset_mfa", "Reset MFA device token"),
    ]


def test_routes_clear_single_tool_and_abstains_on_conceptual_query() -> None:
    scorer = _MockScorer(
        {
            "Busca factura F-102": [
                ToolScore("lookup_invoice", 0.92),
                ToolScore("issue_refund", 0.25),
            ],
            "¿Qué significa HTTP 429?": [
                ToolScore("lookup_invoice", 0.15),
                ToolScore("reset_mfa", 0.12),
            ],
        }
    )
    d1 = route_question_to_tool("Busca factura F-102", _tools(), scorer, min_confidence=0.55)
    assert d1.action == "single_tool"
    assert d1.selected_tools == ("lookup_invoice",)

    d2 = route_question_to_tool("¿Qué significa HTTP 429?", _tools(), scorer, min_confidence=0.55)
    assert d2.action == "no_tool"
    assert d2.selected_tools == ()


def test_ambiguity_margin_requests_clarification_instead_of_guessing() -> None:
    scorer = _MockScorer(
        {
            "arregla mi cobro": [
                ToolScore("lookup_invoice", 0.64),
                ToolScore("issue_refund", 0.60),
            ]
        }
    )
    dec = route_question_to_tool(
        "arregla mi cobro",
        _tools(),
        scorer,
        min_confidence=0.55,
        ambiguity_margin=0.10,
    )
    assert dec.action == "ambiguous_clarify"
    assert dec.selected_tools == ()


def test_multi_tool_routing_for_compound_requests() -> None:
    scorer = _MockScorer(
        {
            "Busca F-102 y reembolsa el cargo": [
                ToolScore("lookup_invoice", 0.88),
                ToolScore("issue_refund", 0.85),
                ToolScore("reset_mfa", 0.05),
            ]
        }
    )
    dec = route_question_to_tool(
        "Busca F-102 y reembolsa el cargo",
        _tools(),
        scorer,
        allow_multi_tool=True,
        multi_tool_threshold=0.75,
    )
    assert dec.action == "multi_tool"
    assert dec.selected_tools == ("lookup_invoice", "issue_refund")


def test_invalid_inputs_raise_value_error() -> None:
    bad_scorer = _MockScorer({"q": [ToolScore("hallucinated_tool", 0.9)]})
    with pytest.raises(ValueError):
        route_question_to_tool("q", _tools(), bad_scorer)
    with pytest.raises(ValueError):
        route_question_to_tool("  ", _tools(), bad_scorer)
    with pytest.raises(ValueError):
        route_question_to_tool("q", _tools(), bad_scorer, min_confidence=1.2)


@pytest.mark.live
def test_live_router_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live tool routing test")
    assert True
