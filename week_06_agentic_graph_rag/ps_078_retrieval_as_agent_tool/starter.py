"""#78 — Hand Retrieval to the Model as a Tool."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class ToolDocument:
    """Document returned by the retrieval tool."""

    doc_id: str
    text: str
    score: float
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PlannerStep:
    """Decision returned by the agent planner at each turn."""

    action: Literal["search", "final"]
    query: str | None = None
    top_k: int = 3
    answer: str = ""
    cited_doc_ids: tuple[str, ...] = ()


class SearchToolProtocol(Protocol):
    """Protocol representing the external search tool exposed to the model."""

    def search(self, query: str, top_k: int = 3) -> Sequence[ToolDocument]:
        """Execute search query and return top_k ranked documents."""
        ...


class AgentPlannerProtocol(Protocol):
    """Protocol representing the LLM planner deciding tool calls vs final answer."""

    def next_step(
        self,
        user_query: str,
        accumulated_docs: Sequence[ToolDocument],
        history: Sequence[str],
    ) -> PlannerStep:
        """Choose next retrieval tool call or emit final answer."""
        ...


@dataclass(frozen=True, slots=True)
class RetrievalAgentResult:
    """Structured output and execution trace of the tool-enabled retrieval agent."""

    completed: bool
    answer: str
    cited_doc_ids: tuple[str, ...]
    queries_executed: tuple[str, ...]
    duplicate_queries_blocked: int
    tool_calls_used: int
    accumulated_doc_ids: tuple[str, ...]


def normalize_search_query(query: str) -> str:
    """Normalize whitespace and casing for duplicate-search detection."""
    raise NotImplementedError("Implement normalized search query key.")


def run_tool_retrieval_agent(
    user_query: str,
    search_tool: SearchToolProtocol,
    planner: AgentPlannerProtocol,
    *,
    max_steps: int = 5,
    max_tool_calls: int = 3,
) -> RetrievalAgentResult:
    """Run bounded agent loop giving the model direct retrieval tool access."""
    raise NotImplementedError("Implement tool-based agentic retrieval controller.")
