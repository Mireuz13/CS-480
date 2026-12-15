from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

# Exact 16 NormalFloat-4 quantization levels from Dettmers et al. (QLoRA, NeurIPS 2023)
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
    raise NotImplementedError("Implement blockwise NF4 quantization and optional double quantization.")


def dequantize_nf4_blockwise(q_tensor: QuantizedNF4Tensor) -> np.ndarray:
    """Reconstruct floating-point matrix from packed NF4 representation."""
    raise NotImplementedError("Implement NF4 nibble unpacking and blockwise rescaling.")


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
    raise NotImplementedError("Implement reproducible QLoRA training and MP10-style evaluation gate.")
