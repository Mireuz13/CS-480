"""#25 — Calibrated Question-to-Tool Router reference solution."""

from __future__ import annotations

import math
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


def _validate_unit(val: float, name: str) -> float:
    if isinstance(val, bool) or not math.isfinite(val) or not (0.0 <= val <= 1.0):
        raise ValueError(f"{name} must be finite in [0.0, 1.0], got {val!r}")
    return float(val)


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
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    _validate_unit(min_confidence, "min_confidence")
    _validate_unit(ambiguity_margin, "ambiguity_margin")
    _validate_unit(multi_tool_threshold, "multi_tool_threshold")

    cleaned_q = query.strip()
    if not tools:
        return RoutingDecision(
            query=cleaned_q,
            action="no_tool",
            selected_tools=(),
            top_confidence=0.0,
            ranked_scores=(),
        )

    valid_names = {t.name for t in tools}
    raw_scores = list(scorer.score_tools(cleaned_q, tools))
    best_by_name: dict[str, float] = {}
    for ts in raw_scores:
        if ts.tool_name not in valid_names:
            raise ValueError(f"Scorer returned unknown tool {ts.tool_name!r}")
        conf = _validate_unit(ts.confidence, f"confidence[{ts.tool_name}]")
        prev = best_by_name.get(ts.tool_name)
        if prev is None or conf > prev:
            best_by_name[ts.tool_name] = conf

    ranked = tuple(
        sorted(
            (ToolScore(name, conf) for name, conf in best_by_name.items()),
            key=lambda ts: (-ts.confidence, ts.tool_name),
        )
    )
    if not ranked or ranked[0].confidence < min_confidence:
        return RoutingDecision(
            query=cleaned_q,
            action="no_tool",
            selected_tools=(),
            top_confidence=ranked[0].confidence if ranked else 0.0,
            ranked_scores=ranked,
        )

    if allow_multi_tool:
        strong = tuple(ts.tool_name for ts in ranked if ts.confidence >= multi_tool_threshold)
        if len(strong) >= 2:
            return RoutingDecision(
                query=cleaned_q,
                action="multi_tool",
                selected_tools=strong,
                top_confidence=ranked[0].confidence,
                ranked_scores=ranked,
            )

    if len(ranked) >= 2:
        gap = ranked[0].confidence - ranked[1].confidence
        if gap < ambiguity_margin and ranked[1].confidence >= min_confidence:
            return RoutingDecision(
                query=cleaned_q,
                action="ambiguous_clarify",
                selected_tools=(),
                top_confidence=ranked[0].confidence,
                ranked_scores=ranked,
            )

    return RoutingDecision(
        query=cleaned_q,
        action="single_tool",
        selected_tools=(ranked[0].tool_name,),
        top_confidence=ranked[0].confidence,
        ranked_scores=ranked,
    )
