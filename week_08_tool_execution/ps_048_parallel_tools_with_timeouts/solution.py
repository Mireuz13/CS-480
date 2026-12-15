"""#48 — Run Async Tools in Parallel with Isolated Per-Call Timeouts solution."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

OutcomeStatus = Literal["ok", "timeout", "error"]


@dataclass(frozen=True, slots=True)
class ToolCallRequest:
    """Async tool invocation emitted in a parallel batch."""

    call_id: str
    tool_name: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ToolCallOutcome:
    """Isolated execution outcome aligned 1-to-1 with ToolCallRequest."""

    call_id: str
    tool_name: str
    status: OutcomeStatus
    output: Any = None
    error: str | None = None
    elapsed_s: float = 0.0


AsyncToolExecutor = Callable[[ToolCallRequest], Awaitable[Any]]


async def _run_one(
    req: ToolCallRequest,
    executor: AsyncToolExecutor,
    semaphore: asyncio.Semaphore,
    timeout_s: float,
) -> ToolCallOutcome:
    start = time.monotonic()
    try:
        async with semaphore:
            output = await asyncio.wait_for(executor(req), timeout=timeout_s)
        return ToolCallOutcome(
            call_id=req.call_id,
            tool_name=req.tool_name,
            status="ok",
            output=output,
            error=None,
            elapsed_s=time.monotonic() - start,
        )
    except TimeoutError:
        return ToolCallOutcome(
            call_id=req.call_id,
            tool_name=req.tool_name,
            status="timeout",
            output=None,
            error=f"Tool '{req.tool_name}' timed out after {timeout_s:.3f}s",
            elapsed_s=time.monotonic() - start,
        )
    except Exception as exc:
        return ToolCallOutcome(
            call_id=req.call_id,
            tool_name=req.tool_name,
            status="error",
            output=None,
            error=f"{type(exc).__name__}: {exc}",
            elapsed_s=time.monotonic() - start,
        )


async def run_parallel_tool_calls(
    calls: Sequence[ToolCallRequest],
    executor: AsyncToolExecutor,
    *,
    timeout_s: float = 1.0,
    max_concurrency: int = 4,
) -> list[ToolCallOutcome]:
    """Execute ``calls`` concurrently with per-call timeouts, concurrency limit, and preserved order."""
    if isinstance(timeout_s, bool) or not math.isfinite(timeout_s) or timeout_s <= 0.0:
        raise ValueError(f"timeout_s must be finite > 0, got {timeout_s!r}")
    if isinstance(max_concurrency, bool) or not isinstance(max_concurrency, int) or max_concurrency <= 0:
        raise ValueError(f"max_concurrency must be positive int, got {max_concurrency!r}")
    if not calls:
        return []

    semaphore = asyncio.Semaphore(max_concurrency)
    # asyncio.gather preserves input index ordering regardless of completion timing.
    results = await asyncio.gather(
        *(_run_one(call, executor, semaphore, timeout_s) for call in calls)
    )
    return list(results)
