"""Tests for #29 — Typed StateGraph With Bounded Conditional Edges."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_029_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
START = mod.START
END = mod.END
GraphRecursionError = mod.GraphRecursionError
ConditionalStateGraph = mod.ConditionalStateGraph
build_draft_critique_graph = mod.build_draft_critique_graph


def test_draft_critique_loop_converges_when_threshold_met() -> None:
    # Passes on revision=1 (second draft attempt)
    g = build_draft_critique_graph(
        score_fn=lambda draft, rev: 0.50 if rev == 0 else 0.92,
        max_revisions=3,
        pass_threshold=0.80,
    )
    res = g.invoke({"prompt": "Spec"})
    assert res.final_state["revisions"] == 1
    assert res.final_state["score"] == 0.92
    assert res.visited_nodes == ("draft", "critique", "revise", "draft", "critique")


def test_max_revisions_terminates_persistently_low_quality_cycle() -> None:
    """Slide 5 sanity check: even when score stays < 0.80, stops cleanly after max_revisions=2."""
    g = build_draft_critique_graph(
        score_fn=lambda draft, rev: 0.40,
        max_revisions=2,
        pass_threshold=0.80,
    )
    res = g.invoke({"prompt": "Hard prompt"})
    assert res.final_state["revisions"] == 2
    assert res.final_state["draft"] == "Hard prompt (v3)"


def test_unbounded_cycle_raises_graph_recursion_error() -> None:
    g = ConditionalStateGraph()
    g.add_node("a", lambda s: {"n": int(s.get("n", 0)) + 1})
    g.add_node("b", lambda s: {})
    g.add_edge(START, "a")
    g.add_conditional_edges("a", lambda _: "again", {"again": "b", "done": END})
    g.add_edge("b", "a")

    with pytest.raises(GraphRecursionError):
        g.invoke({"n": 0}, recursion_limit=4)


def test_invalid_topology_raises_value_error() -> None:
    g = ConditionalStateGraph()
    with pytest.raises(ValueError):
        g.add_edge(START, "missing")
    with pytest.raises(ValueError):
        g.add_node(END, lambda s: {})
    g.add_node("only", lambda s: s)
    g.add_edge(START, "only")
    with pytest.raises(ValueError):
        g.add_conditional_edges("only", lambda _: "x", {})
    res = g.invoke({})
    assert res.visited_nodes == ("only",)
