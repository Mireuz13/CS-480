from __future__ import annotations

import copy
import inspect
import threading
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

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._entries: dict[str, ScratchpadEntry] = {}

    def read(self, key: str) -> ScratchpadEntry | None:
        """Return an immutable snapshot of key, or None if missing."""
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            return ScratchpadEntry(
                key=entry.key,
                value=copy.deepcopy(entry.value),
                version=entry.version,
                updated_by=entry.updated_by,
            )

    def compare_and_set(
        self,
        key: str,
        expected_version: int,
        new_value: Any,
        *,
        writer_id: str,
    ) -> ScratchpadEntry:
        """Atomically update key iff current version matches expected_version."""
        if expected_version < 0:
            raise ValueError("expected_version must be >= 0")
        with self._lock:
            current = self._entries.get(key)
            current_ver = 0 if current is None else current.version
            if current_ver != expected_version:
                raise VersionConflictError(
                    f"Key {key!r} CAS conflict: expected v{expected_version}, found v{current_ver}"
                )
            next_entry = ScratchpadEntry(
                key=key,
                value=copy.deepcopy(new_value),
                version=current_ver + 1,
                updated_by=writer_id,
            )
            self._entries[key] = next_entry
            return ScratchpadEntry(
                key=next_entry.key,
                value=copy.deepcopy(next_entry.value),
                version=next_entry.version,
                updated_by=next_entry.updated_by,
            )

    def append_list_item(self, key: str, item: Any, *, writer_id: str) -> ScratchpadEntry:
        """Thread-safely append an item to the list stored at key."""
        with self._lock:
            current = self._entries.get(key)
            if current is None:
                items: list[Any] = [copy.deepcopy(item)]
                next_ver = 1
            else:
                if not isinstance(current.value, list):
                    raise TypeError(f"Key {key!r} does not hold a list")
                items = list(copy.deepcopy(current.value))
                items.append(copy.deepcopy(item))
                next_ver = current.version + 1
            next_entry = ScratchpadEntry(
                key=key,
                value=items,
                version=next_ver,
                updated_by=writer_id,
            )
            self._entries[key] = next_entry
            return ScratchpadEntry(
                key=next_entry.key,
                value=copy.deepcopy(next_entry.value),
                version=next_entry.version,
                updated_by=next_entry.updated_by,
            )

    async def update_with_retry(
        self,
        key: str,
        transform_fn: Callable[[Any], Awaitable[Any] | Any],
        *,
        writer_id: str,
        max_retries: int = 16,
    ) -> ScratchpadEntry:
        """Run CAS read-modify-write loop with automatic conflict retry."""
        if max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        for _ in range(max_retries + 1):
            snap = self.read(key)
            expected_ver = 0 if snap is None else snap.version
            base_val = None if snap is None else snap.value
            candidate = transform_fn(base_val)
            if inspect.isawaitable(candidate):
                new_val = await candidate
            else:
                new_val = candidate
            try:
                return self.compare_and_set(key, expected_ver, new_val, writer_id=writer_id)
            except VersionConflictError:
                continue
        raise VersionConflictError(
            f"Exhausted {max_retries} CAS retries updating {key!r} for {writer_id!r}"
        )
