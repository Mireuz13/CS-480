"""Suite determinista pytest para w00_14: OpenAI Agents SDK y LangGraph.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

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
END = mod.END
lookup_order = mod.lookup_order
ToolSpec = mod.ToolSpec
SimpleAgentSpec = mod.SimpleAgentSpec
ModelTurnDecision = mod.ModelTurnDecision
AgentStep = mod.AgentStep
AgentRunResult = mod.AgentRunResult
build_order_agent_spec = mod.build_order_agent_spec
run_openai_style_agent = mod.run_openai_style_agent
to_openai_sdk_agent = mod.to_openai_sdk_agent
MiniStateGraph = mod.MiniStateGraph
build_order_langgraph = mod.build_order_langgraph
to_real_langgraph = mod.to_real_langgraph


class _ScriptedPlanner:
    """Planner determinista offline que simula decisiones paso a paso del LLM."""

    def __init__(self, decisions: list[object]) -> None:
        self._decisions = list(decisions)
        self.calls: int = 0

    def decide(
        self,
        *,
        instructions: str,
        messages: list[dict[str, str]],
        tool_names: list[str],
    ) -> object:
        self.calls += 1
        return self._decisions.pop(0)


def test_lookup_order_known_normalized_and_missing() -> None:
    assert "shipped" in lookup_order("ord-101")
    assert "2026-12-16" in lookup_order("  ORD-101 ")
    assert lookup_order("ORD-999") == "Order ORD-999 not found."


def test_build_order_agent_spec_has_lookup_order_tool() -> None:
    spec = build_order_agent_spec(model="gpt-4o-mini")
    assert spec.name == "OrderSupportAgent"
    assert spec.model == "gpt-4o-mini"
    assert [t.name for t in spec.tools] == ["lookup_order"]
    assert spec.tools[0].fn("ORD-202").startswith("Order ORD-202: processing")


def test_run_openai_style_agent_executes_tool_call_then_final_answer() -> None:
    spec = build_order_agent_spec()
    planner = _ScriptedPlanner(
        [
            ModelTurnDecision(tool_name="lookup_order", tool_args={"order_id": "ORD-101"}),
            ModelTurnDecision(final_text="Tu orden ORD-101 fue enviada (ETA 2026-12-16)."),
        ]
    )

    result = run_openai_style_agent(spec, "¿Dónde está mi orden ORD-101?", planner=planner)
    assert isinstance(result, AgentRunResult)
    assert result.tool_calls_used == ["lookup_order"]
    assert "ORD-101" in result.final_output
    assert [s.kind for s in result.steps] == ["tool_call", "tool_result", "final"]
    assert "shipped" in result.steps[1].content
    assert planner.calls == 2


def test_run_openai_style_agent_answers_directly_without_tool() -> None:
    spec = build_order_agent_spec()
    planner = _ScriptedPlanner([ModelTurnDecision(final_text="¿Cuál es tu número de orden?")])

    result = run_openai_style_agent(spec, "Hola", planner=planner)
    assert result.tool_calls_used == []
    assert result.final_output == "¿Cuál es tu número de orden?"
    assert len(result.steps) == 1


def test_run_openai_style_agent_rejects_unknown_tool_and_infinite_loops() -> None:
    spec = build_order_agent_spec()
    bad_tool_planner = _ScriptedPlanner([ModelTurnDecision(tool_name="delete_database")])
    with pytest.raises(ValueError, match="Unknown tool"):
        run_openai_style_agent(spec, "Hola", planner=bad_tool_planner)

    loop_planner = _ScriptedPlanner(
        [
            ModelTurnDecision(tool_name="lookup_order", tool_args={"order_id": "ORD-101"}),
            ModelTurnDecision(tool_name="lookup_order", tool_args={"order_id": "ORD-101"}),
            ModelTurnDecision(tool_name="lookup_order", tool_args={"order_id": "ORD-101"}),
        ]
    )
    with pytest.raises(RuntimeError, match="max_turns"):
        run_openai_style_agent(spec, "Revisa ORD-101", planner=loop_planner, max_turns=2)


def test_order_langgraph_conditional_edge_routes_through_tools_when_order_present() -> None:
    graph = build_order_langgraph()
    initial = {
        "query": "Necesito rastrear mi pedido ord-202 por favor",
        "order_id": None,
        "tool_output": None,
        "answer": "",
        "visited_nodes": [],
    }
    final_state = graph.invoke(initial)  # type: ignore[arg-type]

    assert final_state["order_id"] == "ORD-202"
    assert final_state["visited_nodes"] == ["agent", "tools", "agent"]
    assert "processing" in (final_state["tool_output"] or "")
    assert "ORD-202" in final_state["answer"]
    assert initial["visited_nodes"] == []  # no muta el estado de entrada


def test_order_langgraph_conditional_edge_short_circuits_without_order_id() -> None:
    graph = build_order_langgraph()
    final_state = graph.invoke(
        {
            "query": "¿Atienden los domingos?",
            "order_id": None,
            "tool_output": None,
            "answer": "",
            "visited_nodes": [],
        }
    )

    assert final_state["order_id"] is None
    assert final_state["tool_output"] is None
    assert final_state["visited_nodes"] == ["agent"]
    assert "ORD-101" in final_state["answer"]


def test_mini_state_graph_validates_topology_and_max_steps() -> None:
    empty_graph = MiniStateGraph()
    with pytest.raises(ValueError):
        empty_graph.compile()

    broken = MiniStateGraph()
    broken.add_node("start", lambda s: {})
    broken.set_entry_point("start")
    broken.add_edge("start", "nonexistent")
    with pytest.raises(ValueError):
        broken.compile()

    cyclic = MiniStateGraph()
    cyclic.add_node("a", lambda s: {"visited_nodes": [*s["visited_nodes"], "a"]})
    cyclic.add_node("b", lambda s: {"visited_nodes": [*s["visited_nodes"], "b"]})
    cyclic.set_entry_point("a")
    cyclic.add_edge("a", "b")
    cyclic.add_edge("b", "a")
    compiled_cycle = cyclic.compile()
    with pytest.raises(RuntimeError, match="max_steps"):
        compiled_cycle.invoke(
            {"query": "", "order_id": None, "tool_output": None, "answer": "", "visited_nodes": []},
            max_steps=4,
        )


def test_optional_framework_adapters_build_and_handle_missing_dependencies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import = importlib.import_module

    def _missing(name: str, package: str | None = None) -> object:
        if name in ("agents", "langgraph.graph"):
            raise ImportError(f"Missing {name}")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _missing)
    spec = build_order_agent_spec()
    with pytest.raises(ImportError, match="openai-agents"):
        to_openai_sdk_agent(spec)
    with pytest.raises(ImportError, match="langgraph"):
        to_real_langgraph()

    # Ahora simulamos que ambos SDKs están instalados en el entorno
    class _FakeSDKAgent:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs

    class _FakeStateGraph:
        def __init__(self, schema: object) -> None:
            self.schema = schema
            self.nodes: list[str] = []

        def add_node(self, name: str, fn: object) -> None:
            self.nodes.append(name)

        def set_entry_point(self, name: str) -> None:
            pass

        def add_conditional_edges(self, *args: object) -> None:
            pass

        def add_edge(self, src: str, dst: str) -> None:
            pass

        def compile(self) -> list[str]:
            return self.nodes

    fake_agents = SimpleNamespace(Agent=_FakeSDKAgent, function_tool=lambda fn: fn)
    fake_lg = SimpleNamespace(StateGraph=_FakeStateGraph, END="__end__")

    def _present(name: str, package: str | None = None) -> object:
        if name == "agents":
            return fake_agents
        if name == "langgraph.graph":
            return fake_lg
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _present)
    sdk_agent = to_openai_sdk_agent(spec)
    assert sdk_agent.kwargs["name"] == "OrderSupportAgent"
    assert len(sdk_agent.kwargs["tools"]) == 1

    compiled_lg = to_real_langgraph()
    assert compiled_lg == ["agent", "tools"]


@pytest.mark.live
def test_live_openai_agents_sdk() -> None:
    if importlib.util.find_spec("agents") is None or not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("Requires `openai-agents` installed and OPENAI_API_KEY set.")

    from agents import Runner  # type: ignore[import-not-found]

    sdk_agent = to_openai_sdk_agent(build_order_agent_spec())
    result = Runner.run_sync(sdk_agent, "Check status of order ORD-101.")
    assert "ORD-101" in str(result.final_output) or "shipped" in str(result.final_output).lower()


@pytest.mark.live
def test_live_langgraph_real_execution() -> None:
    if importlib.util.find_spec("langgraph") is None or not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("Requires `langgraph` installed and OPENAI_API_KEY set.")

    real_graph = to_real_langgraph()
    state = real_graph.invoke(
        {
            "query": "Where is ORD-303?",
            "order_id": None,
            "tool_output": None,
            "answer": "",
            "visited_nodes": [],
        }
    )
    assert state["visited_nodes"] == ["agent", "tools", "agent"]
    assert "delivered" in state["answer"].lower()
