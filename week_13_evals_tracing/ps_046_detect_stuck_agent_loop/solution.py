from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class LoopStep:
    """Single executed agent action and resulting observation signature."""

    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)
    status: Literal["ok", "error"] = "ok"
    observation_key: str = ""


@dataclass(frozen=True, slots=True)
class LoopDetectionResult:
    """Verdict from analyzing an agent trajectory for non-productive spin loops."""

    stuck: bool
    pattern: Literal["none", "identical_repeat", "periodic_cycle", "error_streak"]
    cycle_period: int | None
    detail: str


def _action_sig(step: LoopStep) -> tuple[str, str]:
    canon_args = json.dumps(step.args, sort_keys=True, separators=(",", ":"))
    return (step.tool_name, canon_args)


def _full_state_sig(step: LoopStep) -> tuple[str, str, str, str]:
    tool, args_s = _action_sig(step)
    return (tool, args_s, step.status, step.observation_key.strip())


def detect_stuck_loop(
    steps: Sequence[LoopStep],
    *,
    repeat_threshold: int = 3,
    max_cycle_period: int = 3,
    error_streak_threshold: int = 3,
) -> LoopDetectionResult:
    """Detect non-progressive identical repeats, A<->B cycles, or identical error streaks."""
    if repeat_threshold < 2 or max_cycle_period < 2 or error_streak_threshold < 2:
        raise ValueError("Threshold parameters must be at least 2")
    if not steps:
        return LoopDetectionResult(stuck=False, pattern="none", cycle_period=None, detail="Empty trajectory")

    # 1) Identical repeat streak: same (tool, args, status, observation) N times consecutively at tail
    if len(steps) >= repeat_threshold:
        tail_sigs = [_full_state_sig(s) for s in steps[-repeat_threshold:]]
        if len(set(tail_sigs)) == 1:
            return LoopDetectionResult(
                stuck=True,
                pattern="identical_repeat",
                cycle_period=1,
                detail=f"Repeated identical call {steps[-1].tool_name}({tail_sigs[0][1]}) {repeat_threshold} times",
            )

    # 2) Periodic cycle of length p >= 2 repeated twice cleanly with zero progress: tail[-2p:-p] == tail[-p:]
    state_sigs = [_full_state_sig(s) for s in steps]
    for period in range(2, max_cycle_period + 1):
        if len(state_sigs) >= period * 2:
            block_a = state_sigs[-2 * period : -period]
            block_b = state_sigs[-period:]
            if block_a == block_b and len(set(block_b)) > 1:
                cycle_tools = " -> ".join(s.tool_name for s in steps[-period:])
                return LoopDetectionResult(
                    stuck=True,
                    pattern="periodic_cycle",
                    cycle_period=period,
                    detail=f"Oscillating period-{period} cycle with stale observations: {cycle_tools}",
                )

    # 3) Consecutive same-error failure streak (even if agent varies arguments slightly)
    if len(steps) >= error_streak_threshold:
        err_tail = steps[-error_streak_threshold:]
        if all(s.status == "error" for s in err_tail):
            obs_keys = {s.observation_key.strip() for s in err_tail}
            if len(obs_keys) == 1 and next(iter(obs_keys)) != "":
                return LoopDetectionResult(
                    stuck=True,
                    pattern="error_streak",
                    cycle_period=None,
                    detail=f"Hit identical error {error_streak_threshold} times consecutively: {next(iter(obs_keys))}",
                )

    return LoopDetectionResult(stuck=False, pattern="none", cycle_period=None, detail="Healthy progression")
