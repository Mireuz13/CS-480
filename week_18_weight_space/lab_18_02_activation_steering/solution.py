from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass

import numpy as np

ActivationHook = Callable[[np.ndarray], np.ndarray]


@dataclass(frozen=True, slots=True)
class AlphaSweepPoint:
    """Behavior calibration trade-off for one steering strength alpha."""

    alpha: float
    target_behavior_rate: float
    coherence_retention: float


def extract_steering_vector(
    positive_activations: np.ndarray,
    negative_activations: np.ndarray,
    *,
    normalize: bool = True,
) -> np.ndarray:
    """Compute contrastively paired Difference-in-Means vector mean(pos) - mean(neg)."""
    pos = np.asarray(positive_activations, dtype=np.float64)
    neg = np.asarray(negative_activations, dtype=np.float64)
    if pos.ndim != 2 or neg.ndim != 2 or pos.shape[1] != neg.shape[1]:
        raise ValueError("Activations must be 2D matrices sharing hidden dimension")
    diff = np.mean(pos, axis=0) - np.mean(neg, axis=0)
    if not normalize:
        return np.asarray(diff, dtype=np.float64)
    norm = float(np.linalg.norm(diff))
    if norm <= 1e-12:
        raise ValueError("Contrastive difference vector has zero norm")
    return np.asarray(diff / norm, dtype=np.float64)


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits, axis=-1, keepdims=True)
    exps = np.exp(shifted)
    return np.asarray(exps / np.sum(exps, axis=-1, keepdims=True), dtype=np.float64)


class SteerableResidualModel:
    """Two-layer residual MLP with PyTorch-style forward hooks and context cleanup."""

    def __init__(self, hidden_dim: int = 8, num_classes: int = 3, seed: int = 12) -> None:
        rng = np.random.default_rng(seed)
        self.w_layers = [
            rng.normal(0.0, 0.4, size=(hidden_dim, hidden_dim)),
            rng.normal(0.0, 0.4, size=(hidden_dim, hidden_dim)),
        ]
        self.head = rng.normal(0.0, 0.6, size=(hidden_dim, num_classes))
        self._hooks: dict[int, list[ActivationHook]] = {0: [], 1: []}

    def forward(self, x: np.ndarray, *, return_hidden_layer: int | None = None) -> np.ndarray:
        """Compute residual forward pass applying any registered layer hooks."""
        h = np.asarray(x, dtype=np.float64)
        for idx, w in enumerate(self.w_layers):
            h = h + np.tanh(h @ w.T)
            for hook in self._hooks[idx]:
                h = hook(h)
            if return_hidden_layer == idx:
                return np.asarray(h, dtype=np.float64)
        return np.asarray(h @ self.head, dtype=np.float64)

    @contextmanager
    def steering_hook(self, layer_index: int, steering_vec: np.ndarray, *, alpha: float) -> Iterator[None]:
        """Temporarily inject (+ alpha * steering_vec) at layer_index with leak-free cleanup."""
        if layer_index not in self._hooks:
            raise IndexError(f"Unknown layer_index: {layer_index}")
        vec = np.asarray(steering_vec, dtype=np.float64)

        def _hook(hidden: np.ndarray) -> np.ndarray:
            return np.asarray(hidden + float(alpha) * vec, dtype=np.float64)

        self._hooks[layer_index].append(_hook)
        try:
            yield
        finally:
            self._hooks[layer_index].remove(_hook)


def evaluate_alpha_sweep(
    model: SteerableResidualModel,
    probe_inputs: np.ndarray,
    steering_vec: np.ndarray,
    *,
    layer_index: int = 0,
    target_class_index: int = 2,
    alphas: Sequence[float] = (0.0, 0.5, 1.5, 3.0),
) -> list[AlphaSweepPoint]:
    """Sweep steering intensity alpha without leaking hooks across evaluation points."""
    base_probs = _softmax(model.forward(probe_inputs))
    base_non_target = np.argmax(base_probs, axis=-1) != target_class_index

    points: list[AlphaSweepPoint] = []
    for alpha in alphas:
        with model.steering_hook(layer_index, steering_vec, alpha=alpha):
            steered_probs = _softmax(model.forward(probe_inputs))
        preds = np.argmax(steered_probs, axis=-1)
        behavior_rate = float(np.mean(preds == target_class_index))
        kl_drift = float(
            np.mean(
                np.sum(
                    base_probs * np.log(np.clip(base_probs, 1e-9, 1.0) / np.clip(steered_probs, 1e-9, 1.0)),
                    axis=-1,
                )
            )
        )
        coherence = max(0.0, 1.0 / (1.0 + kl_drift)) if np.any(base_non_target) else 1.0
        points.append(
            AlphaSweepPoint(
                alpha=float(alpha),
                target_behavior_rate=behavior_rate,
                coherence_retention=coherence,
            )
        )
    return points
