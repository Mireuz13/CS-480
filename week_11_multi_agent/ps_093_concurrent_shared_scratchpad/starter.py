from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any


class VersionConflictError(RuntimeError):
    """Raised when compare_and_set observes a stale expected_version."""


@dataclass(frozen=True, slots=True)
class ScratchpadEntry:
    """Versioned immutable snapshot of a scratchpad entry."""

    key: str
    value: Any
    version: int
    updated_by: str


class SharedScratchpad:
    """Concurrency-safe shared scratchpad supporting locks and optimistic CAS."""

    def read(self, key: str) -> ScratchpadEntry | None:
        """Return an immutable snapshot of key, or None if missing."""
        raise NotImplementedError("Implement thread/async-safe snapshot reader.")

    def compare_and_set(
        self,
        key: str,
        expected_version: int,
        new_value: Any,
        *,
        writer_id: str,
    ) -> ScratchpadEntry:
        """Atomically update key iff current version matches expected_version."""
        raise NotImplementedError("Implement atomic optimistic CAS update.")

    def append_list_item(self, key: str, item: Any, *, writer_id: str) -> ScratchpadEntry:
        """Thread-safely append an item to the list stored at key."""
        raise NotImplementedError("Implement lock-protected list append.")

    async def update_with_retry(
        self,
        key: str,
        transform_fn: Callable[[Any], Awaitable[Any] | Any],
        *,
        writer_id: str,
        max_retries: int = 16,
    ) -> ScratchpadEntry:
        """Run CAS read-modify-write loop with automatic conflict retry."""
        raise NotImplementedError("Implement optimistic retry loop preventing lost updates.")
