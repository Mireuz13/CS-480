from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BudgetedTask:
    """Weighted subtask with worst-case estimated token reservation."""

    task_id: str
    priority: int
    estimated_tokens: int
    payload: str


@dataclass(frozen=True, slots=True)
class BudgetOutcome:
    """Audit report of executed vs skipped tasks and remaining token budget."""

    executed_ids: list[str]
    skipped_ids: list[str]
    total_tokens_spent: int
    remaining_budget: int
    results: dict[str, str]


TaskRunner = Callable[[BudgetedTask], Awaitable[tuple[str, int]]]


async def run_budgeted_fanout(
    tasks: Sequence[BudgetedTask],
    runner: TaskRunner,
    *,
    total_budget: int,
    max_concurrency: int = 3,
) -> BudgetOutcome:
    """Execute prioritized subtasks under atomic lock-protected budget reservation."""
    raise NotImplementedError("Implement two-phase budget reservation preventing TOCTOU overrun.")
