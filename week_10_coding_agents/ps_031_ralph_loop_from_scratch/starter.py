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
    raise NotImplementedError("Implement stateless prompt builder from disk state.")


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
    raise NotImplementedError("Implement disk-backed Ralph loop with verification gating.")
