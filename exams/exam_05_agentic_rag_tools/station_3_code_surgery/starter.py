"""Exam 05 Station 3 — Broken Agentic RAG & Tool Platform (fix the 4 silent bugs)."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolItem:
    """Tool metadata for RBAC selection and dispatching."""

    name: str
    description: str
    token_cost: int
    allowed_roles: AbstractSet[str]
    required_args: tuple[str, ...]
    int_args: tuple[str, ...]
    allowed_args: AbstractSet[str]
    handler: Callable[..., Any]


def validate_search_filter(
    raw_filter: Mapping[str, Any],
    *,
    session_tenant: str,
    allowed_fields: AbstractSet[str],
) -> dict[str, Any]:
    """Enforce session_tenant lock and reject unauthorized filter keys."""
    # BUG 1: allows unknown keys and lets raw_filter["tenant"] override session_tenant!
    merged = {"tenant": session_tenant}
    merged.update(raw_filter)
    _ = allowed_fields
    return merged


def select_crag_context(
    local_docs: Sequence[tuple[str, float]],
    external_docs: Sequence[str],
    *,
    lower_threshold: float = 0.30,
) -> tuple[str, list[str]]:
    """Apply CRAG verdict: 'correct', 'ambiguous', or 'incorrect' (purging bad local docs)."""
    if not local_docs or max(score for _, score in local_docs) < lower_threshold:
        # BUG 2: keeps local stale texts mixed alongside external_docs on 'incorrect'!
        return "incorrect", [txt for txt, _ in local_docs] + list(external_docs)
    if max(score for _, score in local_docs) >= 0.70:
        return "correct", [txt for txt, score in local_docs if score >= lower_threshold]
    return "ambiguous", [txt for txt, score in local_docs if score >= lower_threshold] + list(
        external_docs
    )


def select_authorized_tools(
    query: str,
    tools: Sequence[ToolItem],
    *,
    user_role: str,
    max_tools: int = 2,
    token_budget: int = 300,
) -> list[ToolItem]:
    """Filter by RBAC first, then pick top matching tools within max_tools & token_budget."""
    q_words = set(query.lower().split())

    def _rel(t: ToolItem) -> int:
        return len(q_words & set(t.description.lower().split()))

    # BUG 3: ranks ALL tools and slices [:max_tools] BEFORE RBAC role filtering!
    top_candidates = sorted(tools, key=lambda t: (-_rel(t), t.name))[:max_tools]
    selected: list[ToolItem] = []
    used = 0
    for t in top_candidates:
        if user_role in t.allowed_roles and (used + t.token_cost) <= token_budget:
            selected.append(t)
            used += t.token_cost
    return selected


def dispatch_tool_call(
    tool: ToolItem,
    arguments_json: str,
    *,
    user_role: str,
) -> dict[str, Any]:
    """Validate role + strict args (no bool-as-int, no unknown args) and redact errors."""
    # BUG 4: ignores RBAC denial flag, lets bool pass isinstance(..., int), drops unknown args,
    # and leaks sensitive paths/DSNs with retryable=True!
    _ = user_role
    try:
        raw = json.loads(arguments_json)
        if not isinstance(raw, dict):
            return {"ok": False, "retryable": True, "error": "args must be object"}
        for req in tool.required_args:
            if req not in raw:
                return {"ok": False, "retryable": True, "error": f"missing {req}"}
        for int_k in tool.int_args:
            if int_k in raw and not isinstance(raw[int_k], int):
                return {"ok": False, "retryable": True, "error": f"{int_k} must be int"}
        clean = {k: v for k, v in raw.items() if k in tool.allowed_args}
        return {"ok": True, "output": tool.handler(**clean)}
    except Exception as exc:
        return {"ok": False, "retryable": True, "error": str(exc)}
