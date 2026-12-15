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
    raise NotImplementedError("Implement contrastive activation steering vector extractor.")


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
        raise NotImplementedError("Implement residual forward pass invoking registered hooks.")

    @contextmanager
    def steering_hook(self, layer_index: int, steering_vec: np.ndarray, *, alpha: float) -> Iterator[None]:
        """Temporarily inject (+ alpha * steering_vec) at layer_index with leak-free cleanup."""
        raise NotImplementedError("Implement leak-free context-managed forward hook.")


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
    raise NotImplementedError("Implement calibrated steering intensity sweep.")
