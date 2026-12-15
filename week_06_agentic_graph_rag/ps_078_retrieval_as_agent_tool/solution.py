"""#78 — Hand Retrieval to the Model as a Tool reference solution."""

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
    return " ".join(query.strip().lower().split())


def _validate_positive_int(val: int, name: str) -> None:
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        raise ValueError(f"{name} must be a positive integer, got {val!r}")


def run_tool_retrieval_agent(
    user_query: str,
    search_tool: SearchToolProtocol,
    planner: AgentPlannerProtocol,
    *,
    max_steps: int = 5,
    max_tool_calls: int = 3,
) -> RetrievalAgentResult:
    """Run bounded agent loop giving the model direct retrieval tool access."""
    if not isinstance(user_query, str) or not user_query.strip():
        raise ValueError("user_query must be a non-empty string")
    _validate_positive_int(max_steps, "max_steps")
    _validate_positive_int(max_tool_calls, "max_tool_calls")

    cleaned_query = user_query.strip()
    docs_by_id: dict[str, ToolDocument] = {}
    history: list[str] = []
    seen_queries: set[tuple[str, int]] = set()
    queries_executed: list[str] = []
    duplicate_blocked = 0
    tool_calls_used = 0

    for _step_idx in range(max_steps):
        ordered_docs = sorted(
            docs_by_id.values(), key=lambda d: (-d.score, d.doc_id)
        )
        decision = planner.next_step(cleaned_query, ordered_docs, tuple(history))

        if decision.action == "search":
            raw_q = (decision.query or "").strip()
            norm_q = normalize_search_query(raw_q)
            if not norm_q:
                history.append("search_rejected: empty query")
                continue
            if isinstance(decision.top_k, bool) or decision.top_k <= 0:
                history.append(f"search_rejected: invalid top_k={decision.top_k!r}")
                continue
            key = (norm_q, decision.top_k)
            if key in seen_queries:
                duplicate_blocked += 1
                history.append(f"duplicate_query_blocked: '{raw_q}' already executed")
                continue
            if tool_calls_used >= max_tool_calls:
                history.append("search_budget_exhausted: emit final answer from current docs")
                continue

            seen_queries.add(key)
            queries_executed.append(raw_q)
            tool_calls_used += 1
            hits = search_tool.search(raw_q, top_k=decision.top_k)
            fetched_ids: list[str] = []
            for doc in hits:
                fetched_ids.append(doc.doc_id)
                prev = docs_by_id.get(doc.doc_id)
                if prev is None or doc.score > prev.score:
                    docs_by_id[doc.doc_id] = doc
            history.append(f"search_ok({raw_q!r}) -> {fetched_ids}")
            continue

        if decision.action == "final":
            valid_ids = set(docs_by_id.keys())
            bad_cites = [cid for cid in decision.cited_doc_ids if cid not in valid_ids]
            if bad_cites:
                history.append(f"final_rejected_phantom_citations: {bad_cites}")
                continue
            return RetrievalAgentResult(
                completed=True,
                answer=decision.answer.strip(),
                cited_doc_ids=tuple(dict.fromkeys(decision.cited_doc_ids)),
                queries_executed=tuple(queries_executed),
                duplicate_queries_blocked=duplicate_blocked,
                tool_calls_used=tool_calls_used,
                accumulated_doc_ids=tuple(d.doc_id for d in ordered_docs),
            )

        raise ValueError(f"Unknown PlannerStep action: {decision.action!r}")

    final_docs = sorted(docs_by_id.values(), key=lambda d: (-d.score, d.doc_id))
    return RetrievalAgentResult(
        completed=False,
        answer="No se completó una respuesta verificada dentro del presupuesto de pasos.",
        cited_doc_ids=(),
        queries_executed=tuple(queries_executed),
        duplicate_queries_blocked=duplicate_blocked,
        tool_calls_used=tool_calls_used,
        accumulated_doc_ids=tuple(d.doc_id for d in final_docs),
    )
