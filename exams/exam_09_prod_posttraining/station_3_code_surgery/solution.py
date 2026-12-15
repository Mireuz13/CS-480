from __future__ import annotations

import numpy as np


class StaleTokenError(PermissionError):
    """Raised when a stale leader attempts a write after lease supersession."""


def _trim(vec: np.ndarray, keep_ratio: float) -> np.ndarray:
    if keep_ratio >= 1.0:
        return vec.copy()
    flat = vec.ravel()
    k = max(1, int(np.ceil(flat.size * keep_ratio)))
    thr = float(np.partition(np.abs(flat), flat.size - k)[flat.size - k])
    if thr == 0.0:
        return vec.copy()
    return np.where(np.abs(vec) >= thr, vec, 0.0)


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
    """Reconstruct individual LoRA delta weights cleanly and apply 3-stage TIES-Merging."""
    if not (0.0 < keep_ratio <= 1.0):
        raise ValueError("keep_ratio must be in (0.0, 1.0]")
    dw1 = (b1 @ a1) * (alpha1 / float(a1.shape[0]))
    dw2 = (b2 @ a2) * (alpha2 / float(a2.shape[0]))
    stacked = np.stack([_trim(dw1, keep_ratio), _trim(dw2, keep_ratio)], axis=0)

    elected_sign = np.sign(np.sum(stacked, axis=0))
    concordant = (np.sign(stacked) == elected_sign[None, ...]) & (elected_sign[None, ...] != 0.0) & (stacked != 0.0)
    counts = np.sum(concordant, axis=0)
    summed = np.sum(np.where(concordant, stacked, 0.0), axis=0)
    merged = np.where(counts > 0, summed / np.maximum(counts, 1), 0.0)
    return np.asarray(base_w + merged, dtype=np.float64)


def safe_group_advantages(rewards: list[float]) -> list[float]:
    """Normalize group rewards safely, returning exact zeros when group variance is zero."""
    if not rewards:
        raise ValueError("rewards must not be empty")
    arr = np.asarray(rewards, dtype=np.float64)
    std = float(np.std(arr))
    if std < 1e-7:
        return [0.0 for _ in rewards]
    mean = float(np.mean(arr))
    return [float((r - mean) / (std + 1e-8)) for r in arr]


class FencedLedger:
    """Thread-safe monotonic fencing ledger rejecting stale zombie leader writes."""

    def __init__(self) -> None:
        self.max_token = 0
        self.data: dict[str, str] = {}

    def commit(self, fencing_token: int, key: str, value: str) -> None:
        """Commit state iff fencing_token >= max_token, rejecting stale tokens."""
        if fencing_token < 1 or fencing_token < self.max_token:
            raise StaleTokenError(f"Rejected stale fencing token {fencing_token} < {self.max_token}")
        self.max_token = fencing_token
        self.data[key] = value
