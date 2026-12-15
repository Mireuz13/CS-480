from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class AgentTurnOutput:
    """Output returned by one fresh agent iteration."""

    summary: str
    completion_promise: str | None = None


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Outcome of running objective checks (tests/lint) on the workspace."""

    passed: bool
    output: str


@dataclass(frozen=True, slots=True)
class IterationRecord:
    """Audit entry for a single loop iteration."""

    iteration: int
    prompt: str
    summary: str
    promise_seen: bool
    verified: bool
    verifier_output: str


@dataclass(frozen=True, slots=True)
class LoopOutcome:
    """Final status and trace of a Ralph loop run."""

    status: Literal["completed", "max_iterations"]
    iterations_run: int
    progress_path: Path
    history: list[IterationRecord]


class FreshAgentRunner(Protocol):
    """Protocol for an agent invoked with an isolated fresh context each iteration."""

    def run_iteration(self, fresh_prompt: str, workspace: Path, iteration: int) -> AgentTurnOutput:
        """Perform one bounded coding attempt inside workspace."""
        ...


Verifier = Callable[[Path], VerificationResult]


def build_fresh_iteration_prompt(
    goal: str,
    progress_text: str,
    iteration: int,
    last_error: str | None,
) -> str:
    """Build an isolated prompt strictly from goal, disk progress, and latest verifier error."""
    sections = [
        f"ITERATION: {iteration}",
        f"GOAL:\n{goal.strip()}",
        f"DISK_PROGRESS:\n{progress_text.strip() or '(empty)'}",
    ]
    if last_error:
        sections.append(f"LAST_VERIFIER_FAILURE:\n{last_error.strip()}")
    return "\n\n".join(sections)


def _promise_matched(turn: AgentTurnOutput, token: str) -> bool:
    if turn.completion_promise == token:
        return True
    return token in turn.summary


def run_ralph_loop(
    workspace: Path,
    goal: str,
    agent: FreshAgentRunner,
    verifier: Verifier,
    *,
    max_iterations: int = 6,
    completion_promise: str = "<PROMISE_DONE>",
    context_file: str = "progress.md",
    require_promise: bool = True,
) -> LoopOutcome:
    """Execute a Ralph loop resetting conversation context every iteration."""
    if max_iterations < 1:
        raise ValueError("max_iterations must be at least 1")
    workspace.mkdir(parents=True, exist_ok=True)
    progress_path = workspace / context_file
    if not progress_path.exists():
        progress_path.write_text("# Ralph Progress Log\n", encoding="utf-8")

    history: list[IterationRecord] = []
    last_error: str | None = None

    for iteration in range(1, max_iterations + 1):
        disk_progress = progress_path.read_text(encoding="utf-8")
        fresh_prompt = build_fresh_iteration_prompt(goal, disk_progress, iteration, last_error)
        turn = agent.run_iteration(fresh_prompt, workspace, iteration)
        verification = verifier(workspace)
        promise_seen = _promise_matched(turn, completion_promise)

        status_tag = "PASS" if verification.passed else "FAIL"
        entry = f"- Iter {iteration} [{status_tag}]: {turn.summary.strip()}"
        if not verification.passed:
            entry += f" | Err: {verification.output.strip()}"
        with progress_path.open("a", encoding="utf-8") as fh:
            fh.write(entry + "\n")

        history.append(
            IterationRecord(
                iteration=iteration,
                prompt=fresh_prompt,
                summary=turn.summary,
                promise_seen=promise_seen,
                verified=verification.passed,
                verifier_output=verification.output,
            )
        )

        if verification.passed and (promise_seen or not require_promise):
            return LoopOutcome(
                status="completed",
                iterations_run=iteration,
                progress_path=progress_path,
                history=history,
            )

        if verification.passed and require_promise and not promise_seen:
            last_error = f"Checks passed; emit {completion_promise} to finalize."
        else:
            last_error = verification.output

    return LoopOutcome(
        status="max_iterations",
        iterations_run=max_iterations,
        progress_path=progress_path,
        history=history,
    )
