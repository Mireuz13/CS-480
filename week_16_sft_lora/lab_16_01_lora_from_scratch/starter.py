from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class LoRAGradients:
    """Analytic gradients with respect to input activations and trainable A, B adapters."""

    grad_input: np.ndarray
    grad_lora_a: np.ndarray
    grad_lora_b: np.ndarray


class LoRALinear:
    """Low-Rank Adaptation linear layer freezing W while training A (r x d_in) and B (d_out x r)."""

    def __init__(
        self,
        base_weight: np.ndarray,
        *,
        rank: int = 4,
        alpha: float = 8.0,
        bias: np.ndarray | None = None,
        seed: int = 42,
    ) -> None:
        if base_weight.ndim != 2:
            raise ValueError("base_weight must be a 2D matrix (out_features, in_features)")
        if rank < 1 or alpha <= 0.0:
            raise ValueError("rank must be >= 1 and alpha must be positive")
        self.out_features, self.in_features = base_weight.shape
        self.rank = rank
        self.alpha = float(alpha)
        self.scaling = self.alpha / float(self.rank)
        self.base_weight = np.array(base_weight, dtype=np.float64, copy=True)
        self.bias = np.array(bias, dtype=np.float64, copy=True) if bias is not None else None
        self.base_requires_grad = False
        self.merged = False

        rng = np.random.default_rng(seed)
        self.lora_a = rng.normal(0.0, 1.0 / np.sqrt(rank), size=(rank, self.in_features))
        self.lora_b = np.zeros((self.out_features, rank), dtype=np.float64)

    def trainable_parameter_count(self) -> int:
        """Return total number of trainable LoRA adapter parameters (excluding frozen base W)."""
        raise NotImplementedError("Implement trainable parameter counter.")

    def delta_weight(self) -> np.ndarray:
        """Compute effective low-rank delta weight (alpha / rank) * (lora_b @ lora_a)."""
        raise NotImplementedError("Implement low-rank delta reconstruction.")

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Compute forward linear transformation with frozen base W and scaled LoRA residual."""
        raise NotImplementedError("Implement LoRALinear forward pass.")

    def backward(self, x: np.ndarray, grad_output: np.ndarray) -> LoRAGradients:
        """Compute exact analytic gradients for input, lora_a, and lora_b without updating base W."""
        raise NotImplementedError("Implement exact LoRA backward chain-rule gradients.")

    def step(self, grads: LoRAGradients, *, lr: float = 1e-2) -> None:
        """Apply gradient descent strictly to lora_a and lora_b (never mutating base_weight)."""
        raise NotImplementedError("Implement LoRA-only parameter update step.")

    def merge_weights(self) -> None:
        """Idempotently fold delta_weight into base_weight for zero-overhead inference."""
        raise NotImplementedError("Implement idempotent merge_weights.")

    def unmerge_weights(self) -> None:
        """Idempotently subtract folded delta_weight from base_weight."""
        raise NotImplementedError("Implement idempotent unmerge_weights.")
