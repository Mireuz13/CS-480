from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

DivergenceKind = Literal[
    "tool_mismatch",
    "args_mismatch",
    "outcome_mismatch",
    "missing_trailing_turn",
    "extra_trailing_turn",
]


@dataclass(frozen=True, slots=True)
class TraceTurn:
    """Single step inside an agent execution trajectory."""

    turn_index: int
    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)
    status: Literal["ok", "error"] = "ok"
    latency_ms: int = 0
    timestamp: str = ""


@dataclass(frozen=True, slots=True)
class TraceDivergence:
    """First diverging step identified between reference and candidate traces."""

    turn_index: int
    kind: DivergenceKind
    expected_tool: str | None
    observed_tool: str | None
    detail: str


def find_first_divergent_turn(
    expected_trace: Sequence[TraceTurn],
    observed_trace: Sequence[TraceTurn],
    *,
    compare_outcome: bool = True,
) -> TraceDivergence | None:
    """Find the earliest turn where observed_trace diverges from expected_trace."""
    raise NotImplementedError("Implement trace comparator ignoring timestamps and latencies.")
