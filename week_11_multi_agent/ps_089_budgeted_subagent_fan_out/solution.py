from __future__ import annotations

import asyncio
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
    if total_budget < 0:
        raise ValueError("total_budget must be non-negative")
    if max_concurrency < 1:
        raise ValueError("max_concurrency must be at least 1")

    indexed_sorted = sorted(
        enumerate(tasks),
        key=lambda pair: (-pair[1].priority, pair[0]),
    )

    lock = asyncio.Lock()
    sem = asyncio.Semaphore(max_concurrency)
    spent = 0
    reserved = 0
    executed_ids: list[str] = []
    skipped_ids: list[str] = []
    results: dict[str, str] = {}

    async def _attempt(task: BudgetedTask) -> None:
        nonlocal spent, reserved
        if task.estimated_tokens < 0:
            raise ValueError(f"estimated_tokens must be non-negative for {task.task_id}")
        async with sem:
            async with lock:
                if spent + reserved + task.estimated_tokens > total_budget:
                    skipped_ids.append(task.task_id)
                    return
                reserved += task.estimated_tokens

            try:
                text, actual = await runner(task)
            finally:
                async with lock:
                    reserved -= task.estimated_tokens
            async with lock:
                spent += max(0, actual)
                executed_ids.append(task.task_id)
                results[task.task_id] = text

    await asyncio.gather(*(_attempt(task) for _, task in indexed_sorted))

    # Preserve priority-sorted order in audit lists
    priority_rank = {task.task_id: rank for rank, (_, task) in enumerate(indexed_sorted)}
    executed_ids.sort(key=lambda tid: priority_rank[tid])
    skipped_ids.sort(key=lambda tid: priority_rank[tid])

    return BudgetOutcome(
        executed_ids=executed_ids,
        skipped_ids=skipped_ids,
        total_tokens_spent=spent,
        remaining_budget=total_budget - spent,
        results=results,
    )
