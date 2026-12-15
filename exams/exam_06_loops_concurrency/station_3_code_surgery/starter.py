"""Exam 06 Station 3 — Broken Confinement, Idempotency, Budget & State Graph (fix 4 bugs)."""

from __future__ import annotations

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
    if not rel_path.strip():
        raise ValueError("rel_path must not be empty")
    # BUG 1: string prefix without .resolve()/.is_relative_to() allows '..' AND sibling prefixes AND symlinks!
    target = workspace_root / rel_path
    if not str(target).startswith(str(workspace_root)):
        raise PermissionError("Workspace escape blocked")
    return target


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
        # BUG 2: str(dict(args)) fails on reordered keys AND ignores digest mismatches!
        sig = f"{tool_name}:{dict(args)!s}"
        if idempotency_key in self._seen:
            _old_sig, old_res = self._seen[idempotency_key]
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
    spent = 0.0
    executed = 0
    for st in steps:
        # BUG 3: checks budget AFTER executing/charging actual_cost_usd -> exceeds max_budget_usd!
        spent += st.actual_cost_usd
        executed += 1
        if spent > max_budget_usd:
            return "budget_exceeded", executed, spent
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
        # BUG 4: ignores self._checkpoints for loading and overwrites list instead of appending!
        _ = self._checkpoints
        msgs = [{"role": "user", "content": user_text.strip()}]
        reply = f"Counted {len(msgs)} msgs; last={user_text.strip()}"
        msgs = [{"role": "assistant", "content": reply}]
        return msgs
