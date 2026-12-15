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
        return int(self.lora_a.size + self.lora_b.size)

    def delta_weight(self) -> np.ndarray:
        """Compute effective low-rank delta weight (alpha / rank) * (lora_b @ lora_a)."""
        return np.asarray((self.lora_b @ self.lora_a) * self.scaling, dtype=np.float64)

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Compute forward linear transformation with frozen base W and scaled LoRA residual."""
        base_out = x @ self.base_weight.T
        if not self.merged:
            lora_hidden = x @ self.lora_a.T
            lora_out = (lora_hidden @ self.lora_b.T) * self.scaling
            base_out = base_out + lora_out
        if self.bias is not None:
            base_out = base_out + self.bias
        return np.asarray(base_out, dtype=np.float64)

    def backward(self, x: np.ndarray, grad_output: np.ndarray) -> LoRAGradients:
        """Compute exact analytic gradients for input, lora_a, and lora_b without updating base W."""
        if self.merged:
            raise RuntimeError("Unmerge weights before computing adapter backward gradients")
        eff_weight = self.base_weight + self.delta_weight()
        grad_input = grad_output @ eff_weight

        # y_lora = scale * (x @ A.T) @ B.T -> let h = x @ A.T (N, r)
        h = x @ self.lora_a.T
        grad_b = (grad_output.T @ h) * self.scaling
        grad_h = (grad_output @ self.lora_b) * self.scaling
        grad_a = grad_h.T @ x
        return LoRAGradients(
            grad_input=np.asarray(grad_input, dtype=np.float64),
            grad_lora_a=np.asarray(grad_a, dtype=np.float64),
            grad_lora_b=np.asarray(grad_b, dtype=np.float64),
        )

    def step(self, grads: LoRAGradients, *, lr: float = 1e-2) -> None:
        """Apply gradient descent strictly to lora_a and lora_b (never mutating base_weight)."""
        if self.merged:
            raise RuntimeError("Cannot update merged weights directly")
        self.lora_a = self.lora_a - lr * grads.grad_lora_a
        self.lora_b = self.lora_b - lr * grads.grad_lora_b

    def merge_weights(self) -> None:
        """Idempotently fold delta_weight into base_weight for zero-overhead inference."""
        if self.merged:
            return
        self.base_weight = self.base_weight + self.delta_weight()
        self.merged = True

    def unmerge_weights(self) -> None:
        """Idempotently subtract folded delta_weight from base_weight."""
        if not self.merged:
            return
        self.base_weight = self.base_weight - self.delta_weight()
        self.merged = False
