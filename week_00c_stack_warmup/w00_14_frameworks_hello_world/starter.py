"""w00_14: Hola Mundo en OpenAI Agents SDK y LangGraph (w00_14_frameworks_hello_world).

Semana: week_00c_stack_warmup
Modo: implement | Stack: openai-agents / langgraph (live+mock) | Dificultad: warmup

Implementa las primitivas agénticas y constructores respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_14_frameworks_hello_world/test_solution.py -v -m "not live"
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, TypedDict

END: str = "__end__"

ORDER_DB: dict[str, dict[str, str]] = {
    "ORD-101": {"status": "shipped", "eta": "2026-12-16"},
    "ORD-202": {"status": "processing", "eta": "2026-12-19"},
    "ORD-303": {"status": "delivered", "eta": "2026-12-10"},
}


def lookup_order(order_id: str) -> str:
    """Consulta determinista de una orden por su identificador (ej. `ORD-101`)."""
    raise NotImplementedError("TODO: Implementa lookup_order en starter.py")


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
    """Construye `SimpleAgentSpec` llamado `'OrderSupportAgent'` con la herramienta `lookup_order`."""
    raise NotImplementedError("TODO: Implementa build_order_agent_spec en starter.py")


def run_openai_style_agent(
    agent: SimpleAgentSpec,
    user_input: str,
    *,
    planner: AgentPlannerProtocol,
    max_turns: int = 5,
) -> AgentRunResult:
    """Ejecuta el bucle de turnos del agente estilo OpenAI Agents SDK de forma acotada.

    Reglas:
    - Valida `max_turns >= 1` (`ValueError`) y `user_input.strip()` no vacío (`ValueError`).
    - En cada turno llama a `planner.decide(instructions=..., messages=..., tool_names=...)`.
    - Si `decision.tool_name` no es `None`: busca la herramienta (`ValueError` si no existe),
      ejecuta `tool.fn(**decision.tool_args)`, registra pasos `"tool_call"` y `"tool_result"`,
      y añade el resultado al historial `messages`.
    - Si `decision.final_text` no es `None`: registra paso `"final"` y retorna `AgentRunResult`.
    - Si un turno no devuelve ni herramienta ni texto final, lanza `ValueError`.
    - Si se agota `max_turns` sin respuesta final, lanza `RuntimeError`.
    """
    raise NotImplementedError("TODO: Implementa run_openai_style_agent en starter.py")


def to_openai_sdk_agent(spec: SimpleAgentSpec) -> Any:
    """Convierte `SimpleAgentSpec` en un `agents.Agent` real usando import perezoso.

    Si `openai-agents` (`agents`) no está instalado, lanza `ImportError` con instrucción
    de instalación (`uv sync --extra agents`).
    """
    raise NotImplementedError("TODO: Implementa to_openai_sdk_agent en starter.py")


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
        self._nodes = nodes
        self._edges = edges
        self._conditional_edges = conditional_edges

    def invoke(self, initial_state: AgentGraphState, *, max_steps: int = 20) -> AgentGraphState:
        """Ejecuta el grafo desde `entry_point` hasta alcanzar `END` (`'__end__'`).

        Reglas:
        - Trabaja sobre una copia superficial del estado (y copia nueva de `visited_nodes`).
        - En cada nodo aplica la actualización parcial devuelta sobre el estado actual.
        - Si existe una arista condicional para el nodo actual, evalúa `router(state)` y
          resuelve el destino en `path_map` (`ValueError` si clave desconocida).
        - Si supera `max_steps`, lanza `RuntimeError` para evitar ciclos infinitos.
        """
        raise NotImplementedError("TODO: Implementa CompiledMiniGraph.invoke en starter.py")


class MiniStateGraph:
    """Constructor minimalista de grafos con API compatible con `langgraph.graph.StateGraph`."""

    def __init__(self) -> None:
        self._nodes: dict[str, NodeFn] = {}
        self._edges: dict[str, str] = {}
        self._conditional_edges: dict[str, tuple[RouterFn, dict[str, str]]] = {}
        self._entry_point: str | None = None

    def add_node(self, name: str, fn: NodeFn) -> None:
        """Registra un nodo (nombre no reservado distinto de `END`)."""
        raise NotImplementedError("TODO: Implementa MiniStateGraph.add_node en starter.py")

    def set_entry_point(self, name: str) -> None:
        """Define el nodo inicial del grafo."""
        raise NotImplementedError("TODO: Implementa MiniStateGraph.set_entry_point en starter.py")

    def add_edge(self, source: str, target: str) -> None:
        """Agrega una arista determinista `source -> target` (`target` puede ser `END`)."""
        raise NotImplementedError("TODO: Implementa MiniStateGraph.add_edge en starter.py")

    def add_conditional_edges(
        self,
        source: str,
        router: RouterFn,
        path_map: dict[str, str],
    ) -> None:
        """Agrega bifurcación condicional desde `source` según `router(state)`."""
        raise NotImplementedError(
            "TODO: Implementa MiniStateGraph.add_conditional_edges en starter.py"
        )

    def compile(self) -> CompiledMiniGraph:
        """Valida la topología (`entry_point` definido y nodos existentes) y compila."""
        raise NotImplementedError("TODO: Implementa MiniStateGraph.compile en starter.py")


def build_order_langgraph() -> CompiledMiniGraph:
    """Construye el grafo mínimo de 2 nodos (`'agent'` y `'tools'`) + conditional edge.

    Flujo esperado:
    - Nodo `'agent'`:
      - Registra `'agent'` en `visited_nodes`.
      - Si `tool_output` ya existe, construye `answer` usando `tool_output`.
      - Si no existe `tool_output`, busca un patrón `ORD-\\d+` en `query` (insensible a
        mayúsculas): si aparece, guarda `order_id` en mayúsculas; si no, define `answer`
        pidiendo indicar un ID de orden (ej. `'ORD-101'`).
    - Arista condicional desde `'agent'`:
      - Si `order_id` no es `None` y `tool_output` es `None` -> `'tools'`.
      - En caso contrario -> `END`.
    - Nodo `'tools'`: registra `'tools'` en `visited_nodes`, ejecuta `lookup_order(order_id)`
      y guarda `tool_output`, con arista fija de regreso a `'agent'`.
    """
    raise NotImplementedError("TODO: Implementa build_order_langgraph en starter.py")


def to_real_langgraph() -> Any:
    """Construye y compila el mismo grafo usando `langgraph.graph.StateGraph` real.

    Si `langgraph` no está instalado, lanza `ImportError` con instrucción (`uv sync --extra agents`).
    """
    raise NotImplementedError("TODO: Implementa to_real_langgraph en starter.py")
