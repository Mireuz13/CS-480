"""#25 — Calibrated Question-to-Tool Router."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

RouteAction = Literal["single_tool", "multi_tool", "no_tool", "ambiguous_clarify"]


@dataclass(frozen=True, slots=True)
class ToolRouteSpec:
    """Registered tool candidate available to the router."""

    name: str
    description: str
    keywords: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ToolScore:
    """Scored candidate tool emitted by a routing scorer."""

    tool_name: str
    confidence: float


class RouteScorerProtocol(Protocol):
    """Protocol for offline/live semantic query-to-tool confidence scoring."""

    def score_tools(
        self, query: str, candidates: Sequence[ToolRouteSpec]
    ) -> Sequence[ToolScore]:
        """Return confidence scores in [0.0, 1.0] for candidate tools."""
        ...


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    """Final routing outcome with abstention / multi-tool / ambiguity distinction."""

    query: str
    action: RouteAction
    selected_tools: tuple[str, ...]
    top_confidence: float
    ranked_scores: tuple[ToolScore, ...]


def route_question_to_tool(
    query: str,
    tools: Sequence[ToolRouteSpec],
    scorer: RouteScorerProtocol,
    *,
    min_confidence: float = 0.55,
    ambiguity_margin: float = 0.10,
    allow_multi_tool: bool = False,
    multi_tool_threshold: float = 0.75,
) -> RoutingDecision:
    """Route ``query`` accurately with no-tool abstinence and ambiguity protection."""
    raise NotImplementedError("Implement calibrated question-to-tool router.")
