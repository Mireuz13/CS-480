"""#105 — Idempotent Tool Execution reference solution."""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any


class IdempotencyConflictError(ValueError):
    """Raised when an idempotency key is reused with different arguments."""


@dataclass(frozen=True, slots=True)
class IdempotentExecutionOutcome:
    """Execution outcome tracking whether the operation actually executed or replayed."""

    idempotency_key: str
    replayed: bool
    result: Any


def compute_args_digest(tool_name: str, arguments: Mapping[str, Any]) -> str:
    """Compute canonical order-independent SHA-256 digest of tool name + JSON arguments."""
    canonical_args = json.dumps(
        dict(arguments),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    payload = f"{tool_name.strip()}:{canonical_args}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class IdempotentToolExecutor:
    """Thread-safe tool wrapper guaranteeing at-most-once execution per idempotency_key."""

    def __init__(self) -> None:
        self._records: dict[str, tuple[str, Any]] = {}
        self._lock = threading.Lock()

    def execute(
        self,
        idempotency_key: str,
        tool_name: str,
        arguments: Mapping[str, Any],
        handler: Callable[[Mapping[str, Any]], Any],
    ) -> IdempotentExecutionOutcome:
        """Execute ``handler`` once per key, replay on matching payload, fail on conflict."""
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key must not be empty")
        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ValueError("tool_name must not be empty")

        key = idempotency_key.strip()
        digest = compute_args_digest(tool_name, arguments)

        with self._lock:
            existing = self._records.get(key)
            if existing is not None:
                stored_digest, stored_res = existing
                if stored_digest != digest:
                    raise IdempotencyConflictError(
                        f"Idempotency key {key!r} reused with conflicting tool/arguments."
                    )
                return IdempotentExecutionOutcome(
                    idempotency_key=key,
                    replayed=True,
                    result=stored_res,
                )

            # Execute inside lock only after confirming new key; do not poison key on exception!
            res = handler(arguments)
            self._records[key] = (digest, res)
            return IdempotentExecutionOutcome(
                idempotency_key=key,
                replayed=False,
                result=res,
            )
