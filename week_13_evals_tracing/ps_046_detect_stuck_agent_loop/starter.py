from __future__ import annotations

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


def detect_stuck_loop(
    steps: Sequence[LoopStep],
    *,
    repeat_threshold: int = 3,
    max_cycle_period: int = 3,
    error_streak_threshold: int = 3,
) -> LoopDetectionResult:
    """Detect non-progressive identical repeats, A<->B cycles, or identical error streaks."""
    raise NotImplementedError("Implement signature-aware stuck loop detector.")
