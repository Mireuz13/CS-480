from __future__ import annotations

import math


class PatchConflictError(ValueError):
    """Raised when a surgical patch target is empty, missing, or ambiguous."""


def apply_unique_patch(source: str, old_block: str, new_block: str) -> str:
    """BUGGY STARTER: silently ignores missing targets and replaces duplicate matches."""
    if not old_block:
        return source
    return source.replace(old_block, new_block)


def robust_numeric_consensus(estimates: list[float]) -> float:
    """BUGGY STARTER: arithmetic mean lets one faulty subagent outlier destroy the estimate."""
    if not estimates:
        raise ValueError("estimates must not be empty")
    finite = [x for x in estimates if math.isfinite(x)]
    if not finite:
        raise ValueError("No finite values provided")
    return sum(finite) / len(finite)
