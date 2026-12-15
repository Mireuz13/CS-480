"""Exam 06 Station 3 — Reference solution repairing all 4 silent bugs."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class StepEstimate:
    """Estimated pre-flight cost in USD and finish flag."""

    est_cost_usd: float
    actual_cost_usd: float
    finished: bool
    reply: str


def safe_workspace_file(workspace_root: Path, rel_path: str) -> Path:
    """Resolve ``rel_path`` safely inside ``workspace_root`` blocking traversal and symlinks."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError("rel_path must not be empty")
    if "\x00" in rel_path:
        raise PermissionError("Null byte forbidden in workspace path")

    cleaned = rel_path.strip()
    cand = Path(cleaned)
    if cand.is_absolute():
        raise PermissionError(f"Absolute path forbidden: {cleaned!r}")

    root_res = workspace_root.resolve()
    target_res = (root_res / cand).resolve()
    if not target_res.is_relative_to(root_res) or target_res == root_res:
        raise PermissionError(f"Workspace escape blocked: {cleaned!r}")
    return target_res


def _canonical_digest(tool_name: str, args: Mapping[str, Any]) -> str:
    canon = json.dumps(dict(args), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{tool_name.strip()}:{canon}".encode()).hexdigest()


class IdempotentRunner:
    """At-most-once execution manager keyed by idempotency_key."""

    def __init__(self) -> None:
        self._seen: dict[str, tuple[str, Any]] = {}

    def run(
        self,
        idempotency_key: str,
        tool_name: str,
        args: Mapping[str, Any],
        handler: Callable[[Mapping[str, Any]], Any],
    ) -> tuple[bool, Any]:
        """Return ``(replayed, result)``; raise ValueError if key reused with distinct args."""
        if not idempotency_key.strip():
            raise ValueError("idempotency_key must not be empty")
        sig = _canonical_digest(tool_name, args)
        if idempotency_key in self._seen:
            old_sig, old_res = self._seen[idempotency_key]
            if old_sig != sig:
                raise ValueError(f"Idempotency conflict on key {idempotency_key!r}")
            return True, old_res
        res = handler(args)
        self._seen[idempotency_key] = (sig, res)
        return False, res


def execute_budgeted_steps(
    steps: Sequence[StepEstimate],
    *,
    max_budget_usd: float,
) -> tuple[str, int, float]:
    """Run steps stopping pre-flight if spent + est_cost_usd > max_budget_usd.

    Returns ``(stop_reason, steps_executed, total_spent_usd)``.
    """
    if max_budget_usd < 0.0:
        raise ValueError("max_budget_usd must be >= 0")
    spent = 0.0
    executed = 0
    for st in steps:
        if spent + st.est_cost_usd > max_budget_usd + 1e-12:
            return "budget_exceeded", executed, spent
        spent += st.actual_cost_usd
        executed += 1
        if st.finished:
            return "completed", executed, spent
    return "max_steps_reached", executed, spent


class ThreadStateGraph:
    """Multi-turn state graph persisting message history per thread_id."""

    def __init__(self) -> None:
        self._checkpoints: dict[str, list[dict[str, str]]] = {}

    def invoke(self, thread_id: str, user_text: str) -> list[dict[str, str]]:
        """Append user turn + assistant reply cleanly to thread's checkpointed message list."""
        if not thread_id.strip() or not user_text.strip():
            raise ValueError("thread_id and user_text must not be empty")
        tid = thread_id.strip()
        history = list(self._checkpoints.get(tid, []))
        history.append({"role": "user", "content": user_text.strip()})
        reply = f"Counted {len(history)} msgs; last={user_text.strip()}"
        history.append({"role": "assistant", "content": reply})
        self._checkpoints[tid] = list(history)
        return history
