"""Tests for #78 — Hand Retrieval to the Model as a Tool."""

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
    module_name = f"ps_078_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolDocument = mod.ToolDocument
PlannerStep = mod.PlannerStep
normalize_search_query = mod.normalize_search_query
run_tool_retrieval_agent = mod.run_tool_retrieval_agent


class _MockSearchTool:
    def __init__(self, mapping: dict[str, list[ToolDocument]]) -> None:
        self._mapping = mapping
        self.calls: list[tuple[str, int]] = []

    def search(self, query: str, top_k: int = 3) -> Sequence[ToolDocument]:
        self.calls.append((query, top_k))
        return self._mapping.get(query, [])[:top_k]


class _ScriptedPlanner:
    def __init__(self, steps: list[PlannerStep]) -> None:
        self._steps = steps
        self.turn = 0
        self.histories: list[tuple[str, ...]] = []

    def next_step(
        self,
        user_query: str,
        accumulated_docs: Sequence[ToolDocument],
        history: Sequence[str],
    ) -> PlannerStep:
        self.histories.append(tuple(history))
        idx = min(self.turn, len(self._steps) - 1)
        self.turn += 1
        return self._steps[idx]


def test_agent_executes_multi_step_search_and_dedupes_evidence() -> None:
    tool = _MockSearchTool(
        {
            "billing outage january": [ToolDocument("d_bill", "January outage affected shard 2", 0.9)],
            "v3.2 release notes": [
                ToolDocument("d_bill", "Duplicate lower score", 0.5),
                ToolDocument("d_rel", "v3.2 changed retry delay to 5s", 0.95),
            ],
        }
    )
    planner = _ScriptedPlanner(
        [
            PlannerStep("search", query="billing outage january", top_k=2),
            PlannerStep("search", query="v3.2 release notes", top_k=2),
            PlannerStep(
                "final",
                answer="Shard 2 failed in Jan [d_bill] and v3.2 changed delay to 5s [d_rel].",
                cited_doc_ids=("d_bill", "d_rel"),
            ),
        ]
    )
    res = run_tool_retrieval_agent("Why billing failed and v3.2 changes?", tool, planner)
    assert res.completed is True
    assert res.tool_calls_used == 2
    assert res.cited_doc_ids == ("d_bill", "d_rel")
    assert set(res.accumulated_doc_ids) == {"d_bill", "d_rel"}


def test_duplicate_normalized_queries_are_blocked_without_calling_retriever() -> None:
    tool = _MockSearchTool({"timeout policy": [ToolDocument("d1", "Timeout is 30s", 0.8)]})
    planner = _ScriptedPlanner(
        [
            PlannerStep("search", query="timeout policy", top_k=3),
            PlannerStep("search", query="  TIMEOUT   policy ", top_k=3),
            PlannerStep("final", answer="Timeout is 30s [d1].", cited_doc_ids=("d1",)),
        ]
    )
    res = run_tool_retrieval_agent("timeout?", tool, planner, max_steps=4, max_tool_calls=3)
    assert res.completed is True
    assert res.duplicate_queries_blocked == 1
    assert res.tool_calls_used == 1
    assert len(tool.calls) == 1
    assert "duplicate_query_blocked" in planner.histories[2][-1]


def test_rejects_phantom_citation_and_respects_budget_exhaustion() -> None:
    tool = _MockSearchTool({"q1": [ToolDocument("d1", "Fact", 0.8)], "q2": []})
    planner = _ScriptedPlanner(
        [
            PlannerStep("search", query="q1"),
            PlannerStep("final", answer="Fake [ghost]", cited_doc_ids=("ghost",)),
            PlannerStep("search", query="q2"),
            PlannerStep("search", query="q3_over_budget"),
        ]
    )
    res = run_tool_retrieval_agent("q", tool, planner, max_steps=4, max_tool_calls=1)
    assert res.completed is False
    assert res.tool_calls_used == 1
    assert normalize_search_query("  A   B  ") == "a b"


def test_invalid_inputs_raise_value_error() -> None:
    tool = _MockSearchTool({})
    planner = _ScriptedPlanner([])
    with pytest.raises(ValueError):
        run_tool_retrieval_agent("  ", tool, planner)
    with pytest.raises(ValueError):
        run_tool_retrieval_agent("ok", tool, planner, max_steps=0)
    with pytest.raises(ValueError):
        run_tool_retrieval_agent("ok", tool, planner, max_tool_calls=True)


@pytest.mark.live
def test_live_tool_agent_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live tool agent")
    assert True
