"""#103 — Dynamic Toolset Filtering with RBAC-First and Token Budget."""

from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Protocol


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
    raise NotImplementedError("Implement RBAC-first dynamic toolset filtering.")
