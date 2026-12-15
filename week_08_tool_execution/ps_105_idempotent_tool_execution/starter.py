"""#105 — Idempotent Tool Execution (DEBUG EXERCISE)."""

from __future__ import annotations

import hashlib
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
    # BUG 1: str(dict(arguments)) depends on key insertion order!
    raw = f"{tool_name}:{dict(arguments)!s}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class IdempotentToolExecutor:
    """Tool wrapper guaranteeing at-most-once side-effect execution per idempotency_key."""

    def __init__(self) -> None:
        self._records: dict[str, tuple[str, Any]] = {}

    def execute(
        self,
        idempotency_key: str,
        tool_name: str,
        arguments: Mapping[str, Any],
        handler: Callable[[Mapping[str, Any]], Any],
    ) -> IdempotentExecutionOutcome:
        """Execute ``handler`` once per key, replay on matching payload, fail on conflict."""
        if not idempotency_key.strip():
            raise ValueError("idempotency_key must not be empty")

        digest = compute_args_digest(tool_name, arguments)
        # BUG 2: looks up key only and returns old response even if payload/digest differs!
        # BUG 3: lacks concurrency Lock protecting check-then-execute!
        if idempotency_key in self._records:
            _stored_digest, stored_res = self._records[idempotency_key]
            return IdempotentExecutionOutcome(
                idempotency_key=idempotency_key,
                replayed=True,
                result=stored_res,
            )

        # BUG 4: poisons key permanently with sentinel before transient errors can be retried cleanly
        self._records[idempotency_key] = (digest, None)
        res = handler(arguments)
        self._records[idempotency_key] = (digest, res)
        return IdempotentExecutionOutcome(
            idempotency_key=idempotency_key,
            replayed=False,
            result=res,
        )
