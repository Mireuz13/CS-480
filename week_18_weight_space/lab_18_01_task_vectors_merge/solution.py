from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def lora_to_delta_weight(lora_a: np.ndarray, lora_b: np.ndarray, *, alpha: float) -> np.ndarray:
    """Reconstruct additive full-matrix delta weight (alpha / r) * (lora_b @ lora_a)."""
    if lora_a.ndim != 2 or lora_b.ndim != 2 or lora_a.shape[0] != lora_b.shape[1]:
        raise ValueError("Incompatible LoRA shapes; expected A=(r, in) and B=(out, r)")
    rank = lora_a.shape[0]
    if rank < 1 or alpha <= 0.0:
        raise ValueError("rank must be positive and alpha must be positive")
    return np.asarray((lora_b @ lora_a) * (alpha / float(rank)), dtype=np.float64)


def linear_task_merge(
    base_weight: np.ndarray,
    task_vectors: Sequence[np.ndarray],
    weights: Sequence[float],
) -> np.ndarray:
    """Compute weighted linear task vector addition W_base + sum(w_i * tau_i)."""
    if len(task_vectors) != len(weights):
        raise ValueError("task_vectors and weights must have equal length")
    merged = np.array(base_weight, dtype=np.float64, copy=True)
    for tv, scale in zip(task_vectors, weights, strict=True):
        if tv.shape != merged.shape:
            raise ValueError(f"Shape mismatch: {tv.shape} != {merged.shape}")
        merged = merged + float(scale) * tv
    return np.asarray(merged, dtype=np.float64)


def dare_sparsify(
    task_vector: np.ndarray,
    *,
    drop_rate: float = 0.7,
    seed: int = 42,
) -> np.ndarray:
    """Apply DARE Bernoulli drop mask and rescale remaining elements by 1 / (1 - drop_rate)."""
    if not (0.0 <= drop_rate < 1.0):
        raise ValueError("drop_rate must be in [0.0, 1.0)")
    arr = np.asarray(task_vector, dtype=np.float64)
    if drop_rate == 0.0:
        return arr.copy()
    rng = np.random.default_rng(seed)
    keep_prob = 1.0 - drop_rate
    mask = np.asarray(rng.random(size=arr.shape) < keep_prob, dtype=np.float64)
    return np.asarray((arr * mask) / keep_prob, dtype=np.float64)


def _trim_top_k(vec: np.ndarray, keep_ratio: float) -> np.ndarray:
    if keep_ratio >= 1.0:
        return vec.copy()
    flat = vec.ravel()
    k = max(1, int(np.ceil(flat.size * keep_ratio)))
    abs_vals = np.abs(flat)
    threshold = float(np.partition(abs_vals, flat.size - k)[flat.size - k])
    if threshold == 0.0:
        return vec.copy()
    return np.where(np.abs(vec) >= threshold, vec, 0.0)


def ties_merge_vectors(
    task_vectors: Sequence[np.ndarray],
    *,
    keep_ratio: float = 0.3,
    scaling: float = 1.0,
) -> np.ndarray:
    """Perform 3-stage TIES-Merging: Trim -> Elect Sign -> Disjoint Mean."""
    if not task_vectors:
        raise ValueError("task_vectors must not be empty")
    if not (0.0 < keep_ratio <= 1.0):
        raise ValueError("keep_ratio must be in (0.0, 1.0]")

    ref_shape = task_vectors[0].shape
    trimmed = []
    for tv in task_vectors:
        if tv.shape != ref_shape:
            raise ValueError(f"All task vectors must share shape {ref_shape}, got {tv.shape}")
        trimmed.append(_trim_top_k(np.asarray(tv, dtype=np.float64), keep_ratio))

    stacked = np.stack(trimmed, axis=0)  # (K, ...)
    elected_sign = np.sign(np.sum(stacked, axis=0))  # +1, -1, or 0

    concordant = (np.sign(stacked) == elected_sign[None, ...]) & (elected_sign[None, ...] != 0.0) & (stacked != 0.0)
    agree_counts = np.sum(concordant, axis=0)
    agree_sum = np.sum(np.where(concordant, stacked, 0.0), axis=0)
    disjoint_mean = np.where(agree_counts > 0, agree_sum / np.maximum(agree_counts, 1), 0.0)
    return np.asarray(disjoint_mean * scaling, dtype=np.float64)
