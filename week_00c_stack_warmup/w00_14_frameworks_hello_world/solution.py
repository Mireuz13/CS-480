"""Solución de referencia para w00_14: Hola Mundo en OpenAI Agents SDK y LangGraph."""
from __future__ import annotations

import importlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, TypedDict, cast

END: str = "__end__"

ORDER_DB: dict[str, dict[str, str]] = {
    "ORD-101": {"status": "shipped", "eta": "2026-12-16"},
    "ORD-202": {"status": "processing", "eta": "2026-12-19"},
    "ORD-303": {"status": "delivered", "eta": "2026-12-10"},
}

_ORDER_ID_RE = re.compile(r"\b(ORD-\d+)\b", re.IGNORECASE)


def lookup_order(order_id: str) -> str:
    """Consulta determinista de una orden por su identificador (ej. `ORD-101`)."""
    normalized = order_id.strip().upper()
    record = ORDER_DB.get(normalized)
    if record is None:
        return f"Order {normalized} not found."
    return f"Order {normalized}: {record['status']} (ETA {record['eta']})"


# --- Parte A: Estilo OpenAI Agents SDK ---


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """Descripción declarativa de una herramienta invocable por el agente."""

    name: str
    description: str
    fn: Callable[..., str]


@dataclass(frozen=True, slots=True)
class SimpleAgentSpec:
    """Especificación declarativa de un agente estilo OpenAI Agents SDK."""

    name: str
    instructions: str
    tools: tuple[ToolSpec, ...]
    model: str = "gpt-4o-mini"


@dataclass(frozen=True, slots=True)
class ModelTurnDecision:
    """Decisión de un turno del modelo/planner: llamar herramienta o emitir respuesta final."""

    tool_name: str | None = None
    tool_args: dict[str, Any] = field(default_factory=dict)
    final_text: str | None = None


@dataclass(frozen=True, slots=True)
class AgentStep:
    """Traza estructurada de ejecución paso a paso."""

    kind: Literal["tool_call", "tool_result", "final"]
    name: str
    content: str


@dataclass(frozen=True, slots=True)
class AgentRunResult:
    """Resultado final de la ejecución del agente."""

    final_output: str
    tool_calls_used: list[str]
    steps: list[AgentStep]


class AgentPlannerProtocol(Protocol):
    """Protocolo de planificación (reemplazable por LLM real o mock determinista en tests)."""

    def decide(
        self,
        *,
        instructions: str,
        messages: list[dict[str, str]],
        tool_names: list[str],
    ) -> ModelTurnDecision:
        """Devuelve la siguiente acción del agente dado el historial de mensajes."""
        ...


def build_order_agent_spec(model: str = "gpt-4o-mini") -> SimpleAgentSpec:
    """Construye `SimpleAgentSpec` llamado `'OrderSupportAgent'` con `lookup_order`."""
    return SimpleAgentSpec(
        name="OrderSupportAgent",
        instructions=(
            "You are an order support assistant. Use `lookup_order` whenever the user "
            "asks about a specific order ID like ORD-101."
        ),
        tools=(
            ToolSpec(
                name="lookup_order",
                description="Look up order shipping status and ETA by order_id.",
                fn=lookup_order,
            ),
        ),
        model=model,
    )


def run_openai_style_agent(
    agent: SimpleAgentSpec,
    user_input: str,
    *,
    planner: AgentPlannerProtocol,
    max_turns: int = 5,
) -> AgentRunResult:
    """Ejecuta el bucle de turnos del agente estilo OpenAI Agents SDK de forma acotada."""
    if max_turns < 1:
        raise ValueError(f"`max_turns` must be >= 1, got {max_turns}.")
    if not isinstance(user_input, str) or not user_input.strip():
        raise ValueError("`user_input` must be a non-empty string.")

    tools_by_name = {tool.name: tool for tool in agent.tools}
    tool_names = [tool.name for tool in agent.tools]
    messages: list[dict[str, str]] = [{"role": "user", "content": user_input}]
    steps: list[AgentStep] = []
    tool_calls_used: list[str] = []

    for _turn in range(max_turns):
        decision = planner.decide(
            instructions=agent.instructions,
            messages=list(messages),
            tool_names=tool_names,
        )

        if decision.tool_name is not None:
            tool = tools_by_name.get(decision.tool_name)
            if tool is None:
                raise ValueError(f"Unknown tool requested by planner: {decision.tool_name!r}")

            args_repr = repr(decision.tool_args)
            steps.append(AgentStep(kind="tool_call", name=tool.name, content=args_repr))
            output = str(tool.fn(**decision.tool_args))
            tool_calls_used.append(tool.name)
            steps.append(AgentStep(kind="tool_result", name=tool.name, content=output))
            messages.append({"role": "tool", "content": f"{tool.name}: {output}"})
            continue

        if decision.final_text is not None:
            steps.append(AgentStep(kind="final", name=agent.name, content=decision.final_text))
            return AgentRunResult(
                final_output=decision.final_text,
                tool_calls_used=tool_calls_used,
                steps=steps,
            )

        raise ValueError("Planner decision must provide either `tool_name` or `final_text`.")

    raise RuntimeError(f"Agent exceeded `max_turns={max_turns}` without producing a final answer.")


def to_openai_sdk_agent(spec: SimpleAgentSpec) -> Any:
    """Convierte `SimpleAgentSpec` en un `agents.Agent` real usando import perezoso."""
    try:
        agents_mod: Any = importlib.import_module("agents")
    except ImportError as exc:
        raise ImportError(
            "Se requiere la dependencia opcional `openai-agents` para construir un Agent real. "
            "Instálala con `uv sync --extra agents`."
        ) from exc

    agent_cls = agents_mod.Agent
    function_tool = agents_mod.function_tool
    sdk_tools = [function_tool(tool.fn) for tool in spec.tools]
    return agent_cls(
        name=spec.name,
        instructions=spec.instructions,
        model=spec.model,
        tools=sdk_tools,
    )


# --- Parte B: Estilo LangGraph (2 nodos + arista condicional) ---


class AgentGraphState(TypedDict):
    """Estado compartido que fluye entre los nodos del grafo."""

    query: str
    order_id: str | None
    tool_output: str | None
    answer: str
    visited_nodes: list[str]


NodeFn = Callable[[AgentGraphState], dict[str, Any]]
RouterFn = Callable[[AgentGraphState], str]


class CompiledMiniGraph:
    """Grafo de estado compilado listo para ejecutarse con `.invoke(...)`."""

    def __init__(
        self,
        *,
        entry_point: str,
        nodes: dict[str, NodeFn],
        edges: dict[str, str],
        conditional_edges: dict[str, tuple[RouterFn, dict[str, str]]],
    ) -> None:
        self._entry_point = entry_point
        self._nodes = dict(nodes)
        self._edges = dict(edges)
        self._conditional_edges = dict(conditional_edges)

    def invoke(self, initial_state: AgentGraphState, *, max_steps: int = 20) -> AgentGraphState:
        """Ejecuta el grafo desde `entry_point` hasta alcanzar `END`."""
        if max_steps < 1:
            raise ValueError(f"`max_steps` must be >= 1, got {max_steps}.")

        state_dict: dict[str, Any] = dict(initial_state)
        state_dict["visited_nodes"] = list(initial_state.get("visited_nodes", []))
        current: str | None = self._entry_point
        steps_taken = 0

        while current is not None and current != END:
            steps_taken += 1
            if steps_taken > max_steps:
                raise RuntimeError(f"Graph execution exceeded `max_steps={max_steps}`.")

            node_fn = self._nodes[current]
            typed_state = cast(AgentGraphState, state_dict)
            updates = node_fn(typed_state)
            if updates:
                state_dict.update(updates)

            typed_after = cast(AgentGraphState, state_dict)
            if current in self._conditional_edges:
                router, path_map = self._conditional_edges[current]
                route_key = router(typed_after)
                if route_key not in path_map:
                    raise ValueError(
                        f"Router at node {current!r} returned unknown key {route_key!r}."
                    )
                current = path_map[route_key]
            elif current in self._edges:
                current = self._edges[current]
            else:
                current = END

        return cast(AgentGraphState, state_dict)


class MiniStateGraph:
    """Constructor minimalista de grafos con API compatible con `langgraph.graph.StateGraph`."""

    def __init__(self) -> None:
        self._nodes: dict[str, NodeFn] = {}
        self._edges: dict[str, str] = {}
        self._conditional_edges: dict[str, tuple[RouterFn, dict[str, str]]] = {}
        self._entry_point: str | None = None

    def add_node(self, name: str, fn: NodeFn) -> None:
        """Registra un nodo en el grafo."""
        if not name or name == END:
            raise ValueError(f"Invalid node name: {name!r}")
        self._nodes[name] = fn

    def set_entry_point(self, name: str) -> None:
        """Define el nodo inicial del grafo."""
        self._entry_point = name

    def add_edge(self, source: str, target: str) -> None:
        """Agrega una arista determinista `source -> target`."""
        self._edges[source] = target

    def add_conditional_edges(
        self,
        source: str,
        router: RouterFn,
        path_map: dict[str, str],
    ) -> None:
        """Agrega bifurcación condicional desde `source` según `router(state)`."""
        self._conditional_edges[source] = (router, dict(path_map))

    def compile(self) -> CompiledMiniGraph:
        """Valida la topología y devuelve un `CompiledMiniGraph`."""
        if self._entry_point is None or self._entry_point not in self._nodes:
            raise ValueError("Graph must have a valid `entry_point` registered via `add_node`.")

        for src, dst in self._edges.items():
            if src not in self._nodes:
                raise ValueError(f"Edge source node does not exist: {src!r}")
            if dst != END and dst not in self._nodes:
                raise ValueError(f"Edge target node does not exist: {dst!r}")

        for src, (_, path_map) in self._conditional_edges.items():
            if src not in self._nodes:
                raise ValueError(f"Conditional edge source node does not exist: {src!r}")
            for dst in path_map.values():
                if dst != END and dst not in self._nodes:
                    raise ValueError(f"Conditional edge target node does not exist: {dst!r}")

        return CompiledMiniGraph(
            entry_point=self._entry_point,
            nodes=self._nodes,
            edges=self._edges,
            conditional_edges=self._conditional_edges,
        )


def _agent_node(state: AgentGraphState) -> dict[str, Any]:
    visited = [*state.get("visited_nodes", []), "agent"]
    tool_output = state.get("tool_output")
    if tool_output is not None:
        return {
            "visited_nodes": visited,
            "answer": f"Order lookup result: {tool_output}",
        }

    match = _ORDER_ID_RE.search(state.get("query", ""))
    if match:
        return {
            "visited_nodes": visited,
            "order_id": match.group(1).upper(),
        }

    return {
        "visited_nodes": visited,
        "order_id": None,
        "answer": "Please provide a valid order ID (for example, ORD-101).",
    }


def _tools_node(state: AgentGraphState) -> dict[str, Any]:
    visited = [*state.get("visited_nodes", []), "tools"]
    order_id = state.get("order_id") or ""
    return {
        "visited_nodes": visited,
        "tool_output": lookup_order(order_id),
    }


def _route_after_agent(state: AgentGraphState) -> str:
    if state.get("order_id") is not None and state.get("tool_output") is None:
        return "call_tool"
    return "finish"


def build_order_langgraph() -> CompiledMiniGraph:
    """Construye el grafo mínimo de 2 nodos (`'agent'` y `'tools'`) + conditional edge."""
    graph = MiniStateGraph()
    graph.add_node("agent", _agent_node)
    graph.add_node("tools", _tools_node)
    graph.set_entry_point("agent")
    graph.add_conditional_edges(
        "agent",
        _route_after_agent,
        {"call_tool": "tools", "finish": END},
    )
    graph.add_edge("tools", "agent")
    return graph.compile()


def to_real_langgraph() -> Any:
    """Construye y compila el mismo grafo usando `langgraph.graph.StateGraph` real."""
    try:
        lg_graph: Any = importlib.import_module("langgraph.graph")
    except ImportError as exc:
        raise ImportError(
            "Se requiere la dependencia opcional `langgraph` para compilar un StateGraph real. "
            "Instálala con `uv sync --extra agents`."
        ) from exc

    state_graph_cls = lg_graph.StateGraph
    lg_end = lg_graph.END
    builder = state_graph_cls(AgentGraphState)
    builder.add_node("agent", _agent_node)
    builder.add_node("tools", _tools_node)
    builder.set_entry_point("agent")
    builder.add_conditional_edges(
        "agent",
        _route_after_agent,
        {"call_tool": "tools", "finish": lg_end},
    )
    builder.add_edge("tools", "agent")
    return builder.compile()
