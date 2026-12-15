from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass(frozen=True, slots=True)
class PlanTask:
    """Single Markdown checkbox task parsed from a plan file."""

    index: int
    line_number: int
    indent: str
    text: str
    completed: bool


@dataclass(frozen=True, slots=True)
class VerificationOutcome:
    """Verification gate decision for the current plan task."""

    passed: bool
    message: str = ""


@dataclass(frozen=True, slots=True)
class PlanDriverResult:
    """Summary of running the plan-file driver over disk checklists."""

    status: Literal["completed", "blocked", "max_iterations", "empty"]
    completed_tasks: list[str]
    remaining_tasks: list[str]
    iterations_used: int
    history: list[str]


TaskWorker = Callable[[PlanTask, str | None], bool]
TaskVerifier = Callable[[PlanTask], VerificationOutcome]

_TASK_RE = re.compile(r"^(\s*)-\s+\[([ xX])\]\s+(.+?)\s*$")
_FENCE_RE = re.compile(r"^\s*```")


def parse_plan_tasks(plan_markdown: str) -> list[PlanTask]:
    """Parse Markdown task checkboxes outside fenced code blocks."""
    tasks: list[PlanTask] = []
    in_fence = False
    for line_no, raw_line in enumerate(plan_markdown.splitlines()):
        if _FENCE_RE.match(raw_line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _TASK_RE.match(raw_line)
        if not match:
            continue
        indent, box, text = match.groups()
        tasks.append(
            PlanTask(
                index=len(tasks),
                line_number=line_no,
                indent=indent,
                text=text,
                completed=box.lower() == "x",
            )
        )
    return tasks


def mark_task_completed_in_markdown(plan_markdown: str, task: PlanTask) -> str:
    """Surgically flip only the targeted task's '[ ]' marker to '[x]'."""
    lines = plan_markdown.splitlines(keepends=True)
    if task.line_number < 0 or task.line_number >= len(lines):
        raise ValueError(f"line_number {task.line_number} out of range")
    line = lines[task.line_number]
    updated = re.sub(r"^(\s*-\s+)\[ \]", r"\1[x]", line, count=1)
    if updated == line:
        raise ValueError(f"Line {task.line_number} is not an open '[ ]' task: {line!r}")
    lines[task.line_number] = updated
    return "".join(lines)


def drive_plan_file(
    plan_path: Path,
    worker: TaskWorker,
    verifier: TaskVerifier,
    *,
    max_iterations: int = 20,
    max_attempts_per_task: int = 3,
) -> PlanDriverResult:
    """Advance unchecked plan tasks one by one with verification gating."""
    if max_iterations < 1 or max_attempts_per_task < 1:
        raise ValueError("max_iterations and max_attempts_per_task must be positive")
    if not plan_path.exists():
        raise FileNotFoundError(plan_path)

    initial_tasks = parse_plan_tasks(plan_path.read_text(encoding="utf-8"))
    if not initial_tasks:
        return PlanDriverResult(
            status="empty",
            completed_tasks=[],
            remaining_tasks=[],
            iterations_used=0,
            history=[],
        )

    attempts: dict[int, int] = {}
    last_errors: dict[int, str | None] = {}
    history: list[str] = []
    iterations = 0

    while iterations < max_iterations:
        content = plan_path.read_text(encoding="utf-8")
        tasks = parse_plan_tasks(content)
        open_tasks = [t for t in tasks if not t.completed]
        if not open_tasks:
            return PlanDriverResult(
                status="completed",
                completed_tasks=[t.text for t in tasks],
                remaining_tasks=[],
                iterations_used=iterations,
                history=history,
            )

        current = open_tasks[0]
        if attempts.get(current.index, 0) >= max_attempts_per_task:
            return PlanDriverResult(
                status="blocked",
                completed_tasks=[t.text for t in tasks if t.completed],
                remaining_tasks=[t.text for t in open_tasks],
                iterations_used=iterations,
                history=history,
            )

        iterations += 1
        attempts[current.index] = attempts.get(current.index, 0) + 1
        worker_claimed = worker(current, last_errors.get(current.index))
        check = verifier(current)

        if check.passed:
            new_content = mark_task_completed_in_markdown(content, current)
            plan_path.write_text(new_content, encoding="utf-8")
            history.append(f"PASS task[{current.index}]: {current.text}")
            last_errors.pop(current.index, None)
        else:
            last_errors[current.index] = check.message or (
                "worker claimed success but verifier failed" if worker_claimed else "worker failed"
            )
            history.append(f"FAIL task[{current.index}]: {last_errors[current.index]}")
            if attempts[current.index] >= max_attempts_per_task:
                updated_tasks = parse_plan_tasks(plan_path.read_text(encoding="utf-8"))
                return PlanDriverResult(
                    status="blocked",
                    completed_tasks=[t.text for t in updated_tasks if t.completed],
                    remaining_tasks=[t.text for t in updated_tasks if not t.completed],
                    iterations_used=iterations,
                    history=history,
                )

    final_tasks = parse_plan_tasks(plan_path.read_text(encoding="utf-8"))
    if all(t.completed for t in final_tasks):
        return PlanDriverResult(
            status="completed",
            completed_tasks=[t.text for t in final_tasks],
            remaining_tasks=[],
            iterations_used=iterations,
            history=history,
        )
    return PlanDriverResult(
        status="max_iterations",
        completed_tasks=[t.text for t in final_tasks if t.completed],
        remaining_tasks=[t.text for t in final_tasks if not t.completed],
        iterations_used=iterations,
        history=history,
    )
