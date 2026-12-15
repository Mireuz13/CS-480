"""#107 — Deduplicate Repeated Model Tool Calls Safely Across Mutations solution."""

from __future__ import annotations

import json
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class DeduplicatedOutcome:
    """Result metadata tracking deduplicated reads, cache invalidations, and execution."""

    tool_name: str
    cache_hit: bool
    invalidated_epoch: bool
    epoch: int
    output: Any


def canonical_call_signature(tool_name: str, arguments: Mapping[str, Any]) -> str:
    """Return order-independent canonical JSON call signature."""
    if not isinstance(tool_name, str) or not tool_name.strip():
        raise ValueError("tool_name must not be empty")
    canon_args = json.dumps(
        dict(arguments),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return f"{tool_name.strip()}:{canon_args}"


class ToolCallDeduplicator:
    """Epoch-based read-call cache with automatic invalidation on mutating calls."""

    def __init__(self, *, max_cached_entries: int = 128) -> None:
        if isinstance(max_cached_entries, bool) or max_cached_entries <= 0:
            raise ValueError("max_cached_entries must be positive int")
        self._max_entries = max_cached_entries
        self._epoch = 0
        self._cache: OrderedDict[str, Any] = OrderedDict()

    @property
    def current_epoch(self) -> int:
        """Return current invalidation epoch counter."""
        return self._epoch

    def call(
        self,
        tool_name: str,
        arguments: Mapping[str, Any],
        handler: Callable[[Mapping[str, Any]], Any],
        *,
        read_only: bool = True,
    ) -> DeduplicatedOutcome:
        """Execute handler or return cached read result; mutations always advance epoch."""
        sig = canonical_call_signature(tool_name, arguments)

        if not read_only:
            out = handler(arguments)
            self._epoch += 1
            self._cache.clear()
            return DeduplicatedOutcome(
                tool_name=tool_name.strip(),
                cache_hit=False,
                invalidated_epoch=True,
                epoch=self._epoch,
                output=out,
            )

        if sig in self._cache:
            self._cache.move_to_end(sig)
            return DeduplicatedOutcome(
                tool_name=tool_name.strip(),
                cache_hit=True,
                invalidated_epoch=False,
                epoch=self._epoch,
                output=self._cache[sig],
            )

        out = handler(arguments)
        self._cache[sig] = out
        if len(self._cache) > self._max_entries:
            self._cache.popitem(last=False)
        return DeduplicatedOutcome(
            tool_name=tool_name.strip(),
            cache_hit=False,
            invalidated_epoch=False,
            epoch=self._epoch,
            output=out,
        )
