from __future__ import annotations

import numpy as np


class StaleTokenError(PermissionError):
    """Raised when a stale leader attempts a write after lease supersession."""


def ties_merge_lora_pair(
    base_w: np.ndarray,
    a1: np.ndarray,
    b1: np.ndarray,
    alpha1: float,
    a2: np.ndarray,
    b2: np.ndarray,
    alpha2: float,
    *,
    keep_ratio: float = 0.5,
) -> np.ndarray:
    """BUGGY STARTER: averages A and B factors separately producing B1@A2 cross-terms and halving."""
    scale = 0.5 * ((alpha1 / a1.shape[0]) + (alpha2 / a2.shape[0]))
    a_avg = 0.5 * (a1 + a2)
    b_avg = 0.5 * (b1 + b2)
    return np.asarray(base_w + scale * (b_avg @ a_avg), dtype=np.float64)


def safe_group_advantages(rewards: list[float]) -> list[float]:
    """BUGGY STARTER: divides directly by std, raising ZeroDivisionError on uniform groups."""
    arr = np.asarray(rewards, dtype=np.float64)
    mean = float(np.mean(arr))
    std = float(np.std(arr))
    return [float((r - mean) / std) for r in arr]


class FencedLedger:
    """BUGGY STARTER: accepts writes blindly without enforcing monotonic fencing tokens."""

    def __init__(self) -> None:
        self.max_token = 0
        self.data: dict[str, str] = {}

    def commit(self, fencing_token: int, key: str, value: str) -> None:
        """Persist state without rejecting zombie tokens."""
        self.max_token = max(self.max_token, fencing_token)
        self.data[key] = value
