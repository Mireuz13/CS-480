from __future__ import annotations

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


def parse_plan_tasks(plan_markdown: str) -> list[PlanTask]:
    """Parse Markdown task checkboxes outside fenced code blocks."""
    raise NotImplementedError("Implement Markdown task list parser ignoring code fences.")


def mark_task_completed_in_markdown(plan_markdown: str, task: PlanTask) -> str:
    """Surgically flip only the targeted task's '[ ]' marker to '[x]'."""
    raise NotImplementedError("Implement surgical checkbox update preserving headings and notes.")


def drive_plan_file(
    plan_path: Path,
    worker: TaskWorker,
    verifier: TaskVerifier,
    *,
    max_iterations: int = 20,
    max_attempts_per_task: int = 3,
) -> PlanDriverResult:
    """Advance unchecked plan tasks one by one with verification gating."""
    raise NotImplementedError("Implement deterministic Ralph plan-file driver.")
