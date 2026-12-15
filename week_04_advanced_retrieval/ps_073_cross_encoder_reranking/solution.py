"""Solución de referencia para #73: Rerank With a Model That Understands the Question."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class CrossEncoderCandidate:
    """Candidato proveniente de primera etapa para evaluación por Cross-Encoder."""

    doc_id: str
    text: str
    first_stage_score: float = 0.0


@dataclass(frozen=True, slots=True)
class CrossEncoderResult:
    """Resultado calibrado y rankeado por el Cross-Encoder."""

    doc_id: str
    text: str
    first_stage_score: float
    raw_logit: float
    calibrated_prob: float
    blended_score: float
    rank: int


@runtime_checkable
class CrossEncoderModelProtocol(Protocol):
    """Protocolo compatible con `CrossEncoder.predict(pairs)` o mocks deterministas."""

    def predict(self, pairs: Sequence[tuple[str, str]]) -> Sequence[float]:
        """Retorna logits crudos por cada par `(query, document_text)`."""
        ...


def sigmoid(logit: float) -> float:
    """Calcula `1 / (1 + exp(-logit))` numéricamente estable sin overflow."""
    if isinstance(logit, bool) or not isinstance(logit, (int, float)):
        raise TypeError(f"`logit` must be numeric, got {type(logit).__name__}.")
    x = float(logit)
    if not math.isfinite(x):
        raise ValueError(f"`logit` must be finite, got {logit!r}.")
    if x >= 0.0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _validate_unit_float(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"`{name}` must be a float in [0.0, 1.0].")
    num = float(value)
    if not math.isfinite(num) or num < 0.0 or num > 1.0:
        raise ValueError(f"`{name}` must be in [0.0, 1.0], got {value!r}.")
    return num


def cross_encoder_rerank(
    query: str,
    candidates: Sequence[CrossEncoderCandidate],
    model: CrossEncoderModelProtocol,
    *,
    top_k: int = 5,
    batch_size: int = 8,
    alpha: float = 0.8,
    min_prob: float = 0.0,
) -> list[CrossEncoderResult]:
    """Evalúa `(query, text)` en batches, calibra con sigmoide y combina con primera etapa."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("`query` must be a non-empty string.")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0:
        raise ValueError(f"`top_k` must be a non-negative integer, got {top_k!r}.")
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
        raise ValueError(f"`batch_size` must be an integer >= 1, got {batch_size!r}.")
    alpha_val = _validate_unit_float(alpha, "alpha")
    min_p = _validate_unit_float(min_prob, "min_prob")

    if top_k == 0 or not candidates:
        return []

    logits: list[float] = []
    for start in range(0, len(candidates), batch_size):
        chunk = candidates[start : start + batch_size]
        pairs = [(query, cand.text) for cand in chunk]
        batch_logits = list(model.predict(pairs))
        if len(batch_logits) != len(chunk):
            raise ValueError(
                f"CrossEncoder returned {len(batch_logits)} logits for batch size {len(chunk)}."
            )
        for val in batch_logits:
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
                raise ValueError(f"Invalid CrossEncoder logit: {val!r}.")
            logits.append(float(val))

    first_scores = [float(c.first_stage_score) for c in candidates]
    min_fs = min(first_scores)
    max_fs = max(first_scores)
    span_fs = max_fs - min_fs

    items: list[tuple[float, float, float, CrossEncoderCandidate]] = []
    for cand, raw_logit in zip(candidates, logits, strict=True):
        prob = sigmoid(raw_logit)
        if prob < min_p:
            continue
        norm_fs = (float(cand.first_stage_score) - min_fs) / span_fs if span_fs > 0.0 else 0.5
        blended = alpha_val * prob + (1.0 - alpha_val) * norm_fs
        items.append((blended, prob, raw_logit, cand))

    items.sort(key=lambda item: (-item[0], -item[1], item[3].doc_id))
    return [
        CrossEncoderResult(
            doc_id=cand.doc_id,
            text=cand.text,
            first_stage_score=float(cand.first_stage_score),
            raw_logit=raw_logit,
            calibrated_prob=prob,
            blended_score=blended,
            rank=rank,
        )
        for rank, (blended, prob, raw_logit, cand) in enumerate(items[:top_k], start=1)
    ]
