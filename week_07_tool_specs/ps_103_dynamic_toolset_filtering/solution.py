"""#103 — Dynamic Toolset Filtering with RBAC-First and Token Budget solution."""

from __future__ import annotations

import re
from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Protocol

_WORD_RE = re.compile(r"[a-z0-9_]+")


@dataclass(frozen=True, slots=True)
class ToolCatalogEntry:
    """Single registered tool entry with schema token cost and RBAC policy."""

    name: str
    description: str
    token_cost: int
    allowed_roles: AbstractSet[str]
    tags: tuple[str, ...] = ()
    pinned: bool = False
    enabled: bool = True


class ToolRelevanceScorerProtocol(Protocol):
    """Protocol for offline/live semantic query-to-tool relevance scoring."""

    def score(self, query: str, tool: ToolCatalogEntry) -> float:
        """Return relevance score for ``tool`` given ``query``."""
        ...


@dataclass(frozen=True, slots=True)
class FilteredToolset:
    """Filtered subset of authorized tools ready for LLM prompt injection."""

    user_role: str
    selected_tools: tuple[ToolCatalogEntry, ...]
    total_tokens: int
    excluded_by_rbac: tuple[str, ...]
    excluded_by_budget: tuple[str, ...]


def _default_lexical_score(query: str, tool: ToolCatalogEntry) -> float:
    q_toks = set(_WORD_RE.findall(query.lower()))
    if not q_toks:
        return 0.0
    tool_toks = (
        set(_WORD_RE.findall(tool.name.lower().replace("_", " ")))
        | set(_WORD_RE.findall(tool.description.lower()))
        | {t for tag in tool.tags for t in _WORD_RE.findall(tag.lower())}
    )
    return len(q_toks & tool_toks) / len(q_toks)


def _validate_positive_int(val: int, name: str) -> None:
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        raise ValueError(f"{name} must be a positive integer, got {val!r}")


def filter_toolset(
    query: str,
    catalog: Sequence[ToolCatalogEntry],
    *,
    user_role: str,
    token_budget: int,
    max_tools: int = 8,
    scorer: ToolRelevanceScorerProtocol | None = None,
) -> FilteredToolset:
    """Filter catalog enforcing RBAC first, reserving pinned core tools, and capping tokens."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    if not isinstance(user_role, str) or not user_role.strip():
        raise ValueError("user_role must not be empty")
    _validate_positive_int(token_budget, "token_budget")
    _validate_positive_int(max_tools, "max_tools")

    cleaned_q = query.strip()
    role = user_role.strip()

    # Step 1: RBAC and enabled-status filter MUST execute BEFORE scoring/ranking!
    authorized: list[ToolCatalogEntry] = []
    excluded_rbac: list[str] = []
    for entry in catalog:
        if isinstance(entry.token_cost, bool) or entry.token_cost <= 0:
            raise ValueError(f"Tool {entry.name!r} token_cost must be positive int")
        if not entry.enabled or role not in entry.allowed_roles:
            excluded_rbac.append(entry.name)
            continue
        authorized.append(entry)

    # Step 2: Score authorized candidates only
    score_map: dict[str, float] = {}
    for entry in authorized:
        score_map[entry.name] = (
            float(scorer.score(cleaned_q, entry))
            if scorer is not None
            else _default_lexical_score(cleaned_q, entry)
        )

    pinned_tools = sorted(
        (t for t in authorized if t.pinned),
        key=lambda t: (-score_map[t.name], t.token_cost, t.name),
    )
    optional_tools = sorted(
        (t for t in authorized if not t.pinned),
        key=lambda t: (-score_map[t.name], t.token_cost, t.name),
    )

    pinned_cost = sum(t.token_cost for t in pinned_tools)
    if pinned_cost > token_budget:
        raise ValueError(
            f"Pinned core tools require {pinned_cost} tokens, exceeding token_budget={token_budget}"
        )
    if len(pinned_tools) > max_tools:
        raise ValueError(
            f"Pinned core tools count ({len(pinned_tools)}) exceeds max_tools={max_tools}"
        )

    selected: list[ToolCatalogEntry] = list(pinned_tools)
    used_tokens = pinned_cost
    excluded_budget: list[str] = []

    for tool in optional_tools:
        if len(selected) >= max_tools or (used_tokens + tool.token_cost) > token_budget:
            excluded_budget.append(tool.name)
            continue
        selected.append(tool)
        used_tokens += tool.token_cost

    return FilteredToolset(
        user_role=role,
        selected_tools=tuple(selected),
        total_tokens=used_tokens,
        excluded_by_rbac=tuple(excluded_rbac),
        excluded_by_budget=tuple(excluded_budget),
    )
