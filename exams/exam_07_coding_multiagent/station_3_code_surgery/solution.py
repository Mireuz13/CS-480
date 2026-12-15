from __future__ import annotations

import math
from statistics import median


class PatchConflictError(ValueError):
    """Raised when a surgical patch target is empty, missing, or ambiguous."""


def apply_unique_patch(source: str, old_block: str, new_block: str) -> str:
    """Apply a patch strictly when old_block matches exactly once in source."""
    if not old_block:
        raise PatchConflictError("old_block must not be empty")
    occurrences = source.count(old_block)
    if occurrences == 0:
        raise PatchConflictError("old_block not found in source")
    if occurrences > 1:
        raise PatchConflictError(f"Ambiguous patch target: matched {occurrences} times")
    return source.replace(old_block, new_block, 1)


def robust_numeric_consensus(estimates: list[float]) -> float:
    """Reject extreme Byzantine/faulty outliers via MAD and return consensus mean."""
    if not estimates:
        raise ValueError("estimates must not be empty")
    finite = [float(x) for x in estimates if math.isfinite(x)]
    if not finite:
        raise ValueError("No finite values provided")

    med = float(median(finite))
    devs = [abs(x - med) for x in finite]
    mad = float(median(devs))

    inliers: list[float] = []
    for x in finite:
        dev = abs(x - med)
        if mad > 0.0:
            z = 0.6745 * dev / mad
            keep = z <= 3.5
        else:
            keep = dev <= max(abs(med) * 0.25, 1e-6)
        if keep:
            inliers.append(x)

    pool = inliers if inliers else finite
    return sum(pool) / len(pool)
