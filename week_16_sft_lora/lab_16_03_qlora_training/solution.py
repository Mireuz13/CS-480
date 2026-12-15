from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

NF4_LEVELS: np.ndarray = np.array(
    [
        -1.0,
        -0.6961928009986877,
        -0.5250730514526367,
        -0.39491748809814453,
        -0.28444138169288635,
        -0.18477343022823334,
        -0.09105003625154495,
        0.0,
        0.07958029955625534,
        0.16093020141124725,
        0.24611230194568634,
        0.33791524171829224,
        0.44070982933044434,
        0.5626170039176941,
        0.7229568362236023,
        1.0,
    ],
    dtype=np.float64,
)


@dataclass(frozen=True, slots=True)
class QuantizedNF4Tensor:
    """4-bit packed NormalFloat representation with block-wise absmax scaling."""

    packed_nibbles: np.ndarray
    scales: np.ndarray
    original_shape: tuple[int, int]
    block_size: int
    double_quant_meta: tuple[np.ndarray, float] | None = None

    def storage_bytes(self) -> int:
        """Total serialized byte footprint (4-bit packed weights + scales)."""
        scale_bytes = self.double_quant_meta[0].nbytes + 8 if self.double_quant_meta else self.scales.nbytes
        return int(self.packed_nibbles.nbytes + scale_bytes)


@dataclass(frozen=True, slots=True)
class QLoRAEvalReport:
    """Training + MP10-style gate comparison between base and tuned QLoRA model."""

    base_mse: float
    tuned_mse: float
    compression_ratio_vs_fp32: float
    gate_passed: bool
    critical_regression: bool


def quantize_nf4_blockwise(
    weight: np.ndarray,
    *,
    block_size: int = 64,
    double_quant: bool = True,
) -> QuantizedNF4Tensor:
    """Quantize a 2D weight matrix to 4-bit packed NF4 with per-block absmax."""
    if weight.ndim != 2 or block_size < 1:
        raise ValueError("weight must be 2D and block_size must be positive")
    flat = weight.astype(np.float64).ravel()
    pad = (-len(flat)) % block_size
    padded = np.pad(flat, (0, pad), mode="constant") if pad else flat
    blocks = padded.reshape(-1, block_size)

    scales = np.max(np.abs(blocks), axis=1)
    safe_scales = np.where(scales > 1e-12, scales, 1.0)
    normed = blocks / safe_scales[:, None]

    # Nearest NF4 quantile index (0..15)
    dists = np.abs(normed.ravel()[:, None] - NF4_LEVELS[None, :])
    indices = np.argmin(dists, axis=1).astype(np.uint8)
    if len(indices) % 2 != 0:
        indices = np.pad(indices, (0, 1), mode="constant")
    packed = ((indices[0::2] << 4) | indices[1::2]).astype(np.uint8)

    dq_meta: tuple[np.ndarray, float] | None = None
    out_scales = scales.astype(np.float32)
    if double_quant and len(scales) > 0:
        super_scale = float(np.max(scales))
        safe_super = super_scale if super_scale > 1e-12 else 1.0
        q_scales = np.clip(np.round((scales / safe_super) * 255.0), 0, 255).astype(np.uint8)
        dq_meta = (q_scales, safe_super)

    rows, cols = weight.shape
    return QuantizedNF4Tensor(
        packed_nibbles=packed,
        scales=out_scales,
        original_shape=(rows, cols),
        block_size=block_size,
        double_quant_meta=dq_meta,
    )


def dequantize_nf4_blockwise(q_tensor: QuantizedNF4Tensor) -> np.ndarray:
    """Reconstruct floating-point matrix from packed NF4 representation."""
    rows, cols = q_tensor.original_shape
    total_elems = rows * cols
    high = (q_tensor.packed_nibbles >> 4) & 0x0F
    low = q_tensor.packed_nibbles & 0x0F
    unpacked_idx = np.empty(len(q_tensor.packed_nibbles) * 2, dtype=np.int64)
    unpacked_idx[0::2] = high
    unpacked_idx[1::2] = low

    n_blocks = len(q_tensor.scales)
    padded_len = n_blocks * q_tensor.block_size
    normed = NF4_LEVELS[unpacked_idx[:padded_len]].reshape(n_blocks, q_tensor.block_size)

    if q_tensor.double_quant_meta is not None:
        q_scales, super_scale = q_tensor.double_quant_meta
        scales = (q_scales.astype(np.float64) / 255.0) * super_scale
    else:
        scales = q_tensor.scales.astype(np.float64)

    restored = (normed * scales[:, None]).ravel()[:total_elems]
    return np.asarray(restored.reshape(rows, cols), dtype=np.float64)


def train_and_eval_qlora(
    base_weight: np.ndarray,
    train_x: np.ndarray,
    train_y: np.ndarray,
    eval_x: np.ndarray,
    eval_y: np.ndarray,
    *,
    critical_eval_indices: Sequence[int] = (0,),
    rank: int = 4,
    alpha: float = 8.0,
    steps: int = 40,
    lr: float = 0.05,
    block_size: int = 16,
    seed: int = 42,
) -> QLoRAEvalReport:
    """Quantize base weights to NF4, fine-tune LoRA adapters, and gate against regressions."""
    if rank < 1 or steps < 1:
        raise ValueError("rank and steps must be positive")
    q_base = quantize_nf4_blockwise(base_weight, block_size=block_size, double_quant=True)
    w_deq = dequantize_nf4_blockwise(q_base)

    out_dim, in_dim = base_weight.shape
    scale = alpha / float(rank)
    rng = np.random.default_rng(seed)
    lora_a = rng.normal(0.0, 1.0 / np.sqrt(rank), size=(rank, in_dim))
    lora_b = np.zeros((out_dim, rank), dtype=np.float64)

    base_eval_pred = eval_x @ w_deq.T
    base_mse = float(np.mean((base_eval_pred - eval_y) ** 2))
    base_crit_errs = [float(np.mean((base_eval_pred[i] - eval_y[i]) ** 2)) for i in critical_eval_indices]

    n_train = max(1, len(train_x))
    for _ in range(steps):
        h = train_x @ lora_a.T
        pred = train_x @ w_deq.T + (h @ lora_b.T) * scale
        grad_out = (2.0 / n_train) * (pred - train_y) / out_dim
        grad_b = (grad_out.T @ h) * scale
        grad_h = (grad_out @ lora_b) * scale
        grad_a = grad_h.T @ train_x
        lora_a = lora_a - lr * grad_a
        lora_b = lora_b - lr * grad_b

    tuned_pred = eval_x @ w_deq.T + ((eval_x @ lora_a.T) @ lora_b.T) * scale
    tuned_mse = float(np.mean((tuned_pred - eval_y) ** 2))
    tuned_crit_errs = [float(np.mean((tuned_pred[i] - eval_y[i]) ** 2)) for i in critical_eval_indices]

    crit_reg = any(tc > bc + 1e-6 for tc, bc in zip(tuned_crit_errs, base_crit_errs, strict=True))
    fp32_bytes = float(base_weight.size * 4)
    comp_ratio = fp32_bytes / max(1, q_base.storage_bytes())

    return QLoRAEvalReport(
        base_mse=base_mse,
        tuned_mse=tuned_mse,
        compression_ratio_vs_fp32=comp_ratio,
        gate_passed=(tuned_mse < base_mse) and (not crit_reg),
        critical_regression=crit_reg,
    )
