from __future__ import annotations

import asyncio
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
    if max_concurrency < 1:
        raise ValueError("max_concurrency must be at least 1")
    if not tasks:
        return MergedFanoutResult(findings=[], tasks_completed=0, unique_sources=[])

    sem = asyncio.Semaphore(max_concurrency)

    async def _run_one(pos: int, subtask: Subtask) -> tuple[int, Subtask, list[WorkerFinding]]:
        async with sem:
            items = await worker.run(subtask)
            return (subtask.index, subtask, items)

    raw_results = await asyncio.gather(*(_run_one(i, t) for i, t in enumerate(tasks)))
    ordered_batches = sorted(raw_results, key=lambda row: (row[0], row[1].task_id))

    merged_by_key: dict[str, tuple[int, WorkerFinding]] = {}
    order_seq = 0
    for _idx, _subtask, batch in ordered_batches:
        for item in batch:
            norm_key = " ".join(item.claim.strip().lower().split())
            if not norm_key:
                continue
            if norm_key not in merged_by_key:
                merged_by_key[norm_key] = (order_seq, item)
                order_seq += 1
            else:
                first_pos, existing = merged_by_key[norm_key]
                combined_sources = tuple(dict.fromkeys([*existing.sources, *item.sources]))
                chosen_conf = max(existing.confidence, item.confidence)
                chosen_tid = item.task_id if item.confidence > existing.confidence else existing.task_id
                chosen_claim = item.claim if item.confidence > existing.confidence else existing.claim
                merged_by_key[norm_key] = (
                    first_pos,
                    WorkerFinding(
                        task_id=chosen_tid,
                        claim=chosen_claim,
                        confidence=chosen_conf,
                        sources=combined_sources,
                    ),
                )

    ordered_findings = [
        finding for _, finding in sorted(merged_by_key.values(), key=lambda pair: pair[0])
    ]
    all_sources = list(dict.fromkeys(src for f in ordered_findings for src in f.sources))
    return MergedFanoutResult(
        findings=ordered_findings,
        tasks_completed=len(ordered_batches),
        unique_sources=all_sources,
    )
