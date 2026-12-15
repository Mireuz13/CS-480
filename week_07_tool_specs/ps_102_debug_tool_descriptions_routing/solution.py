"""#102 — Debug Tool Descriptions & Routing Collisions reference solution."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

_WORD_RE = re.compile(r"[a-z0-9_]+")
_NEG_SPLIT_RE = re.compile(r"\bDO NOT USE WHEN\s*:\s*", re.IGNORECASE)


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


SUPPORT_TOOL_CATALOG: tuple[ToolDescriptor, ...] = (
    ToolDescriptor(
        name="refund_payment",
        description=(
            "Issue a monetary refund or return money back for an already settled duplicate "
            "or erroneous charge_id. DO NOT USE WHEN: cancelling future monthly renewals, "
            "updating payment card details, or downloading an invoice receipt."
        ),
        tags=("refund", "money back", "duplicate charge", "reimburse", "charge_id"),
    ),
    ToolDescriptor(
        name="cancel_subscription",
        description=(
            "Stop and cancel recurring monthly or annual subscription renewals for future "
            "cycles without issuing past refunds. DO NOT USE WHEN: returning money for a past "
            "charge, replacing a credit card, or reading invoice line items."
        ),
        tags=("cancel", "unsubscribe", "stop renewal", "recurring", "subscription"),
    ),
    ToolDescriptor(
        name="update_payment_card",
        description=(
            "Replace or rotate the stored credit debit card expiration CVV or billing method "
            "for upcoming payments. DO NOT USE WHEN: refunding money, stopping a subscription "
            "plan, or checking past invoice PDF totals."
        ),
        tags=("card", "visa", "mastercard", "expired", "payment method", "replace"),
    ),
    ToolDescriptor(
        name="get_invoice_status",
        description=(
            "Fetch read-only invoice status download PDF link itemized receipt totals and tax "
            "breakdown by invoice_id. DO NOT USE WHEN: refunding charges, cancelling "
            "subscriptions, or updating a credit card."
        ),
        tags=("invoice", "receipt", "pdf", "itemized", "tax", "status", "download"),
    ),
)


def parse_positive_and_negative_clauses(description: str) -> tuple[str, str]:
    """Split tool description into ``(positive_scope, negative_exclusions)``."""
    parts = _NEG_SPLIT_RE.split(description, maxsplit=1)
    if len(parts) == 1:
        return parts[0].strip(), ""
    return parts[0].strip(), parts[1].strip()


def score_tool_for_query(query: str, tool: ToolDescriptor) -> float:
    """Compute heuristic routing score using positive scope, tags, and exclusion penalties."""
    q_tokens = set(_WORD_RE.findall(query.lower()))
    if not q_tokens:
        return 0.0

    pos_text, neg_text = parse_positive_and_negative_clauses(tool.description)
    pos_tokens = set(_WORD_RE.findall(pos_text.lower()))
    tag_tokens = {tok for tag in tool.tags for tok in _WORD_RE.findall(tag.lower())}
    neg_tokens = set(_WORD_RE.findall(neg_text.lower())) - tag_tokens

    pos_matches = len(q_tokens & pos_tokens)
    tag_matches = len(q_tokens & tag_tokens)
    neg_matches = len(q_tokens & neg_tokens)

    # Strong reward on positive scope + dedicated trigger tags; penalize negative boundary hits.
    raw = (pos_matches + 1.5 * tag_matches - 1.2 * neg_matches) / len(q_tokens)
    return max(0.0, raw)


def score_and_route(
    query: str,
    tools: Sequence[ToolDescriptor] = SUPPORT_TOOL_CATALOG,
    *,
    min_score: float = 0.25,
    model: RoutingModelProtocol | None = None,
) -> str | None:
    """Select the highest-scoring tool name above min_score, or None if out of scope."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    if isinstance(min_score, bool) or not math.isfinite(min_score) or min_score < 0.0:
        raise ValueError("min_score must be non-negative finite float")

    cleaned_q = query.strip()
    if model is not None:
        return model.select_tool(cleaned_q, tools)
    if not tools:
        return None

    scored = [
        (score_tool_for_query(cleaned_q, tool), tool.name)
        for tool in tools
    ]
    scored.sort(key=lambda item: (-item[0], item[1]))
    top_score, top_name = scored[0]
    if top_score < min_score:
        return None
    return top_name


def evaluate_routing_accuracy(
    cases: Sequence[RoutingBenchmarkCase],
    tools: Sequence[ToolDescriptor] = SUPPORT_TOOL_CATALOG,
) -> float:
    """Return fraction of routing benchmark cases routed to expected_tool."""
    if not cases:
        raise ValueError("cases must not be empty")
    hits = sum(1 for c in cases if score_and_route(c.query, tools) == c.expected_tool)
    return hits / len(cases)
