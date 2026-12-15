"""#29 — Typed StateGraph With Bounded Conditional Edges reference solution."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

START = "__start__"
END = "__end__"


class GraphRecursionError(RuntimeError):
    """Raised when a stateful graph exceeds recursion_limit without reaching END."""


NodeFn = Callable[[Mapping[str, Any]], Mapping[str, Any]]
RouterFn = Callable[[Mapping[str, Any]], str]


@dataclass(frozen=True, slots=True)
class GraphRunResult:
    """Execution output recording final accumulated state and visited node trace."""

    final_state: dict[str, Any]
    visited_nodes: tuple[str, ...]
    steps_executed: int


class ConditionalStateGraph:
    """Minimal typed state-graph builder supporting unconditional and conditional edges."""

    def __init__(self) -> None:
        self._nodes: dict[str, NodeFn] = {}
        self._edges: dict[str, str] = {}
        self._cond_edges: dict[str, tuple[RouterFn, dict[str, str]]] = {}

    def add_node(self, name: str, fn: NodeFn) -> None:
        """Register a named graph node callable."""
        if not name.strip() or name in (START, END):
            raise ValueError(f"Invalid node name: {name!r}")
        if name in self._nodes:
            raise ValueError(f"Duplicate node name: {name!r}")
        self._nodes[name] = fn

    def _validate_target(self, target: str) -> None:
        if target != END and target not in self._nodes:
            raise ValueError(f"Unknown edge target node: {target!r}")

    def add_edge(self, source: str, target: str) -> None:
        """Add deterministic edge source -> target (supporting START and END)."""
        if source != START and source not in self._nodes:
            raise ValueError(f"Unknown edge source node: {source!r}")
        self._validate_target(target)
        if source in self._cond_edges:
            raise ValueError(f"Node {source!r} already has conditional edges")
        self._edges[source] = target

    def add_conditional_edges(
        self,
        source: str,
        router: RouterFn,
        route_map: Mapping[str, str],
    ) -> None:
        """Attach conditional routing function mapping router key -> target node or END."""
        if source != START and source not in self._nodes:
            raise ValueError(f"Unknown conditional edge source node: {source!r}")
        if source in self._edges:
            raise ValueError(f"Node {source!r} already has unconditional edge")
        if not route_map:
            raise ValueError("route_map must not be empty")
        for target in route_map.values():
            self._validate_target(target)
        self._cond_edges[source] = (router, dict(route_map))

    def _next_node(self, source: str, state: Mapping[str, Any]) -> str:
        if source in self._cond_edges:
            router, rmap = self._cond_edges[source]
            branch_key = router(state)
            if branch_key not in rmap:
                raise KeyError(
                    f"Router at {source!r} returned unmapped branch {branch_key!r}; valid={sorted(rmap.keys())}"
                )
            return rmap[branch_key]
        if source in self._edges:
            return self._edges[source]
        return END

    def invoke(
        self,
        initial_state: Mapping[str, Any],
        *,
        recursion_limit: int = 12,
    ) -> GraphRunResult:
        """Execute graph from START until END or raise GraphRecursionError on overflow."""
        if isinstance(recursion_limit, bool) or recursion_limit <= 0:
            raise ValueError("recursion_limit must be positive int")

        state: dict[str, Any] = dict(initial_state)
        visited: list[str] = []
        steps = 0
        current = self._next_node(START, state)

        while current != END:
            if steps >= recursion_limit:
                raise GraphRecursionError(
                    f"Graph exceeded recursion_limit={recursion_limit} while entering {current!r}"
                )
            node_fn = self._nodes[current]
            delta = node_fn(dict(state))
            if delta:
                state.update(delta)
            visited.append(current)
            steps += 1
            current = self._next_node(current, state)

        return GraphRunResult(
            final_state=state,
            visited_nodes=tuple(visited),
            steps_executed=steps,
        )


def build_draft_critique_graph(
    *,
    score_fn: Callable[[str, int], float],
    max_revisions: int = 2,
    pass_threshold: float = 0.80,
) -> ConditionalStateGraph:
    """Build canonical draft -> critique -> (revise | END) workflow bounded by max_revisions."""
    if isinstance(max_revisions, bool) or max_revisions < 0:
        raise ValueError("max_revisions must be non-negative int")

    graph = ConditionalStateGraph()

    def draft_node(state: Mapping[str, Any]) -> Mapping[str, Any]:
        rev = int(state.get("revisions", 0))
        prompt = str(state.get("prompt", ""))
        return {"draft": f"{prompt} (v{rev + 1})"}

    def critique_node(state: Mapping[str, Any]) -> Mapping[str, Any]:
        rev = int(state.get("revisions", 0))
        draft = str(state.get("draft", ""))
        score = float(score_fn(draft, rev))
        return {"score": score}

    def revise_node(state: Mapping[str, Any]) -> Mapping[str, Any]:
        rev = int(state.get("revisions", 0)) + 1
        return {"revisions": rev}

    def route_after_critique(state: Mapping[str, Any]) -> str:
        score = float(state.get("score", 0.0))
        revs = int(state.get("revisions", 0))
        if score >= pass_threshold or revs >= max_revisions:
            return "accept"
        return "revise"

    graph.add_node("draft", draft_node)
    graph.add_node("critique", critique_node)
    graph.add_node("revise", revise_node)

    graph.add_edge(START, "draft")
    graph.add_edge("draft", "critique")
    graph.add_conditional_edges(
        "critique",
        route_after_critique,
        {"accept": END, "revise": "revise"},
    )
    graph.add_edge("revise", "draft")
    return graph
