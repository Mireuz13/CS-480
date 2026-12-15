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
    shared = min(len(expected_trace), len(observed_trace))
    for i in range(shared):
        exp = expected_trace[i]
        obs = observed_trace[i]
        if exp.tool_name != obs.tool_name:
            return TraceDivergence(
                turn_index=i,
                kind="tool_mismatch",
                expected_tool=exp.tool_name,
                observed_tool=obs.tool_name,
                detail=f"Turn {i}: expected tool {exp.tool_name!r}, observed {obs.tool_name!r}",
            )
        if exp.args != obs.args:
            return TraceDivergence(
                turn_index=i,
                kind="args_mismatch",
                expected_tool=exp.tool_name,
                observed_tool=obs.tool_name,
                detail=f"Turn {i}: arguments mismatch for {exp.tool_name!r}: expected {exp.args!r}, got {obs.args!r}",
            )
        if compare_outcome and exp.status != obs.status:
            return TraceDivergence(
                turn_index=i,
                kind="outcome_mismatch",
                expected_tool=exp.tool_name,
                observed_tool=obs.tool_name,
                detail=f"Turn {i}: outcome mismatch for {exp.tool_name!r}: expected {exp.status!r}, got {obs.status!r}",
            )

    if len(observed_trace) < len(expected_trace):
        nxt = expected_trace[shared]
        return TraceDivergence(
            turn_index=shared,
            kind="missing_trailing_turn",
            expected_tool=nxt.tool_name,
            observed_tool=None,
            detail=f"Turn {shared}: observed trace ended prematurely before {nxt.tool_name!r}",
        )
    if len(observed_trace) > len(expected_trace):
        extra = observed_trace[shared]
        return TraceDivergence(
            turn_index=shared,
            kind="extra_trailing_turn",
            expected_tool=None,
            observed_tool=extra.tool_name,
            detail=f"Turn {shared}: unexpected extra step {extra.tool_name!r}",
        )
    return None
