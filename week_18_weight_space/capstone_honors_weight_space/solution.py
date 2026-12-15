from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np


@dataclass(frozen=True, slots=True)
class TrainedLoRAAdapter:
    """Trained domain LoRA adapter weights compatible with shared frozen base_weight."""

    domain: str
    lora_a: np.ndarray
    lora_b: np.ndarray
    alpha: float

    def delta_weight(self) -> np.ndarray:
        """Reconstruct full additive delta matrix (alpha / r) * (lora_b @ lora_a)."""
        rank = self.lora_a.shape[0]
        return np.asarray((self.lora_b @ self.lora_a) * (self.alpha / float(rank)), dtype=np.float64)


@dataclass(frozen=True, slots=True)
class CapstoneBenchmarkTask:
    """Evaluation task classified as pure coding, pure rag, or hybrid_code_rag."""

    task_id: str
    domain: Literal["coding_tools", "rag_citations", "hybrid_code_rag"]
    prompt: str
    features: np.ndarray
    target_vector: np.ndarray


@dataclass(frozen=True, slots=True)
class StrategyScorecard:
    """MP10-style stratified benchmark scorecard for one serving strategy."""

    strategy: Literal["base", "linear_avg", "ties_merged", "multi_lora_router"]
    overall_cosine_accuracy: float
    slice_accuracy: dict[str, float]
    avg_dispatch_overhead_ms: float


@dataclass(frozen=True, slots=True)
class CapstoneReport:
    """Comparative evaluation of Multi-LoRA Routing vs TIES Weight-Space Merging."""

    scorecards: dict[str, StrategyScorecard]
    recommended_strategy: Literal["ties_merged", "multi_lora_router"]
    rationale: str


def train_domain_lora(
    base_weight: np.ndarray,
    train_x: np.ndarray,
    train_y: np.ndarray,
    *,
    domain: str,
    rank: int = 4,
    alpha: float = 8.0,
    steps: int = 60,
    lr: float = 0.08,
    seed: int = 42,
) -> TrainedLoRAAdapter:
    """Freeze base_weight and optimize low-rank adapter matrices (A, B) for domain."""
    if base_weight.ndim != 2 or rank < 1 or steps < 1:
        raise ValueError("base_weight must be 2D; rank and steps must be positive")
    out_dim, in_dim = base_weight.shape
    scale = alpha / float(rank)
    rng = np.random.default_rng(seed)
    lora_a = rng.normal(0.0, 1.0 / np.sqrt(rank), size=(rank, in_dim))
    lora_b = np.zeros((out_dim, rank), dtype=np.float64)

    n = max(1, len(train_x))
    for _ in range(steps):
        h = train_x @ lora_a.T
        pred = train_x @ base_weight.T + (h @ lora_b.T) * scale
        grad_out = (2.0 / n) * (pred - train_y) / out_dim
        grad_b = (grad_out.T @ h) * scale
        grad_h = (grad_out @ lora_b) * scale
        grad_a = grad_h.T @ train_x
        lora_a = lora_a - lr * grad_a
        lora_b = lora_b - lr * grad_b

    return TrainedLoRAAdapter(domain=domain, lora_a=lora_a, lora_b=lora_b, alpha=alpha)


def _trim_keep(vec: np.ndarray, keep_ratio: float) -> np.ndarray:
    if keep_ratio >= 1.0:
        return vec.copy()
    flat = vec.ravel()
    k = max(1, int(np.ceil(flat.size * keep_ratio)))
    thr = float(np.partition(np.abs(flat), flat.size - k)[flat.size - k])
    if thr == 0.0:
        return vec.copy()
    return np.where(np.abs(vec) >= thr, vec, 0.0)


def ties_merge_lora_adapters(
    base_weight: np.ndarray,
    adapters: Sequence[TrainedLoRAAdapter],
    *,
    keep_ratio: float = 0.5,
    scaling: float = 1.0,
) -> np.ndarray:
    """Fuse multiple domain LoRAs via TIES-Merging (Trim -> Elect Sign -> Disjoint Mean)."""
    if not adapters:
        raise ValueError("adapters must not be empty")
    if not (0.0 < keep_ratio <= 1.0):
        raise ValueError("keep_ratio must be in (0.0, 1.0]")

    trimmed = [_trim_keep(ad.delta_weight(), keep_ratio) for ad in adapters]
    stacked = np.stack(trimmed, axis=0)
    elected_sign = np.sign(np.sum(stacked, axis=0))
    concordant = (np.sign(stacked) == elected_sign[None, ...]) & (elected_sign[None, ...] != 0.0) & (stacked != 0.0)
    counts = np.sum(concordant, axis=0)
    summed = np.sum(np.where(concordant, stacked, 0.0), axis=0)
    merged_delta = np.where(counts > 0, summed / np.maximum(counts, 1), 0.0)
    return np.asarray(base_weight + scaling * merged_delta, dtype=np.float64)


def linear_merge_lora_adapters(
    base_weight: np.ndarray,
    adapters: Sequence[TrainedLoRAAdapter],
) -> np.ndarray:
    """Compute naive arithmetic average of domain LoRA deltas added to base_weight."""
    if not adapters:
        raise ValueError("adapters must not be empty")
    avg_delta = np.mean(np.stack([ad.delta_weight() for ad in adapters], axis=0), axis=0)
    return np.asarray(base_weight + avg_delta, dtype=np.float64)


class MultiLoRARouter:
    """Dynamic single-adapter router dispatching requests based on prompt cues."""

    def __init__(
        self,
        base_weight: np.ndarray,
        adapters: Mapping[str, TrainedLoRAAdapter],
        *,
        switch_overhead_ms: float = 2.5,
    ) -> None:
        if not adapters:
            raise ValueError("adapters mapping must not be empty")
        self.base_weight = np.array(base_weight, dtype=np.float64, copy=True)
        self.adapters = dict(adapters)
        self.switch_overhead_ms = switch_overhead_ms

    def route_domain(self, prompt: str) -> str:
        """Select adapter domain key for prompt."""
        low = prompt.lower()
        code_score = sum(1 for kw in ("code", "patch", "function", "test", "tool", "edit") if kw in low)
        rag_score = sum(1 for kw in ("cite", "rag", "source", "document", "ground", "evidence") if kw in low)
        if code_score >= rag_score and "coding_tools" in self.adapters:
            return "coding_tools"
        if "rag_citations" in self.adapters:
            return "rag_citations"
        return next(iter(sorted(self.adapters)))

    def predict(self, prompt: str, features: np.ndarray) -> np.ndarray:
        """Execute base + selected LoRA adapter for a single prompt."""
        domain = self.route_domain(prompt)
        w_eff = self.base_weight + self.adapters[domain].delta_weight()
        return np.asarray(features @ w_eff.T, dtype=np.float64)


def _cosine_sim(pred: np.ndarray, target: np.ndarray) -> float:
    np_p = float(np.linalg.norm(pred))
    np_t = float(np.linalg.norm(target))
    if np_p <= 1e-12 or np_t <= 1e-12:
        return 0.0
    return float(np.dot(pred, target) / (np_p * np_t))


def run_capstone_benchmark(
    base_weight: np.ndarray,
    coding_adapter: TrainedLoRAAdapter,
    rag_adapter: TrainedLoRAAdapter,
    tasks: Sequence[CapstoneBenchmarkTask],
    *,
    ties_keep_ratio: float = 0.5,
    ties_scaling: float = 1.0,
) -> CapstoneReport:
    """Evaluate all 4 strategies on benchmark tasks and recommend merging vs routing."""
    if not tasks:
        raise ValueError("tasks must not be empty")

    w_lin = linear_merge_lora_adapters(base_weight, [coding_adapter, rag_adapter])
    w_ties = ties_merge_lora_adapters(
        base_weight,
        [coding_adapter, rag_adapter],
        keep_ratio=ties_keep_ratio,
        scaling=ties_scaling,
    )
    router = MultiLoRARouter(
        base_weight,
        {coding_adapter.domain: coding_adapter, rag_adapter.domain: rag_adapter},
    )

    static_weights: dict[Literal["base", "linear_avg", "ties_merged"], np.ndarray] = {
        "base": base_weight,
        "linear_avg": w_lin,
        "ties_merged": w_ties,
    }
    scorecards: dict[str, StrategyScorecard] = {}

    for strat_name, w_mat in static_weights.items():
        by_slice: dict[str, list[float]] = defaultdict(list)
        all_sims: list[float] = []
        for t in tasks:
            pred = t.features @ w_mat.T
            sim = _cosine_sim(pred, t.target_vector)
            all_sims.append(sim)
            by_slice[t.domain].append(sim)
        scorecards[strat_name] = StrategyScorecard(
            strategy=strat_name,
            overall_cosine_accuracy=float(sum(all_sims) / len(all_sims)),
            slice_accuracy={k: float(sum(v) / len(v)) for k, v in sorted(by_slice.items())},
            avg_dispatch_overhead_ms=0.0,
        )

    router_slices: dict[str, list[float]] = defaultdict(list)
    router_sims: list[float] = []
    for t in tasks:
        pred = router.predict(t.prompt, t.features)
        sim = _cosine_sim(pred, t.target_vector)
        router_sims.append(sim)
        router_slices[t.domain].append(sim)
    scorecards["multi_lora_router"] = StrategyScorecard(
        strategy="multi_lora_router",
        overall_cosine_accuracy=float(sum(router_sims) / len(router_sims)),
        slice_accuracy={k: float(sum(v) / len(v)) for k, v in sorted(router_slices.items())},
        avg_dispatch_overhead_ms=router.switch_overhead_ms,
    )

    ties_overall = scorecards["ties_merged"].overall_cosine_accuracy
    router_overall = scorecards["multi_lora_router"].overall_cosine_accuracy
    if ties_overall >= router_overall - 0.01:
        rec: Literal["ties_merged", "multi_lora_router"] = "ties_merged"
        rationale = (
            f"TIES merged matches/beats Multi-LoRA overall ({ties_overall:.3f} vs {router_overall:.3f}) "
            "with 0ms adapter dispatch overhead."
        )
    else:
        rec = "multi_lora_router"
        rationale = (
            f"Multi-LoRA router beats TIES merged ({router_overall:.3f} vs {ties_overall:.3f}) "
            "due to pure-slice specialization."
        )

    return CapstoneReport(scorecards=scorecards, recommended_strategy=rec, rationale=rationale)
