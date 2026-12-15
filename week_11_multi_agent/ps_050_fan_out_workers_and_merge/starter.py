from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Subtask:
    """Single parallel research task dispatched to a worker."""

    task_id: str
    index: int
    query: str


@dataclass(frozen=True, slots=True)
class WorkerFinding:
    """One factual claim produced by a worker."""

    task_id: str
    claim: str
    confidence: float
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MergedFanoutResult:
    """Deterministic concurrency-bounded merge of parallel worker findings."""

    findings: list[WorkerFinding]
    tasks_completed: int
    unique_sources: list[str]


class AsyncWorker(Protocol):
    """Async subagent worker protocol."""

    async def run(self, task: Subtask) -> list[WorkerFinding]:
        """Execute research for one subtask."""
        ...


async def fan_out_and_merge(
    tasks: Sequence[Subtask],
    worker: AsyncWorker,
    *,
    max_concurrency: int = 3,
) -> MergedFanoutResult:
    """Run workers concurrently under Semaphore(max_concurrency) and merge deterministically."""
    raise NotImplementedError("Implement bounded async fan-out with timing-independent merge.")
