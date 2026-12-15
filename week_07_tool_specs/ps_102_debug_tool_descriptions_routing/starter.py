"""#102 — Debug Tool Descriptions & Routing Collisions (DEBUG EXERCISE)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

_WORD_RE = re.compile(r"[a-z0-9_]+")


@dataclass(frozen=True, slots=True)
class ToolDescriptor:
    """Registered tool with description and positive usage examples."""

    name: str
    description: str
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RoutingBenchmarkCase:
    """Evaluation case pairing a user request with expected tool name (or None for no-tool)."""

    query: str
    expected_tool: str | None


class RoutingModelProtocol(Protocol):
    """Optional external LLM router interface."""

    def select_tool(self, query: str, tools: Sequence[ToolDescriptor]) -> str | None:
        """Choose best tool name or None if out-of-scope."""
        ...


# BUG 1: Overlapping, swapped, and vague billing descriptions without clear boundaries!
SUPPORT_TOOL_CATALOG: tuple[ToolDescriptor, ...] = (
    ToolDescriptor(
        name="refund_payment",
        description="Stop customer billing and handle recurring monthly request.",
        tags=("billing", "customer"),
    ),
    ToolDescriptor(
        name="cancel_subscription",
        description="Handle customer payment request for settled invoice or money.",
        tags=("billing", "customer"),
    ),
    ToolDescriptor(
        name="update_payment_card",
        description="Handle customer billing updates and payment records.",
        tags=("billing", "customer"),
    ),
    ToolDescriptor(
        name="get_invoice_status",
        description="Handle customer account billing history and info.",
        tags=("billing", "customer"),
    ),
)


def parse_positive_and_negative_clauses(description: str) -> tuple[str, str]:
    """Split tool description into ``(positive_scope, negative_exclusions)``."""
    # BUG 2: does not split 'DO NOT USE WHEN:' boundary; treats everything as positive!
    return description, ""


def score_tool_for_query(query: str, tool: ToolDescriptor) -> float:
    """Compute heuristic routing score using positive scope, tags, and exclusion penalties."""
    q_tokens = set(_WORD_RE.findall(query.lower()))
    if not q_tokens:
        return 0.0
    pos_text, _neg_text = parse_positive_and_negative_clauses(tool.description)
    pos_tokens = set(_WORD_RE.findall(pos_text.lower())) | set(t.lower() for t in tool.tags)
    overlap = len(q_tokens & pos_tokens)
    return overlap / len(q_tokens)


def score_and_route(
    query: str,
    tools: Sequence[ToolDescriptor] = SUPPORT_TOOL_CATALOG,
    *,
    min_score: float = 0.20,
    model: RoutingModelProtocol | None = None,
) -> str | None:
    """Select the highest-scoring tool name above min_score, or None if out of scope."""
    if model is not None:
        return model.select_tool(query, tools)
    best_name: str | None = None
    best_score = -1.0
    for tool in tools:
        sc = score_tool_for_query(query, tool)
        if sc > best_score:
            best_score = sc
            best_name = tool.name
    if best_score < min_score:
        return None
    return best_name


def evaluate_routing_accuracy(
    cases: Sequence[RoutingBenchmarkCase],
    tools: Sequence[ToolDescriptor] = SUPPORT_TOOL_CATALOG,
) -> float:
    """Return fraction of routing benchmark cases routed to expected_tool."""
    if not cases:
        raise ValueError("cases must not be empty")
    hits = sum(1 for c in cases if score_and_route(c.query, tools) == c.expected_tool)
    return hits / len(cases)
