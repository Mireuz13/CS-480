"""#73: Rerank With a Model That Understands the Question (ps_073_cross_encoder_reranking).

Semana: week_04_advanced_retrieval
Modo: implement | Stack: live | Dificultad: medium

Implementa las funciones públicas respetando firmas y type hints.
Ejecuta:
    uv run pytest week_04_advanced_retrieval/ps_073_cross_encoder_reranking/test_solution.py -v -m "not live"
"""
from __future__ import annotations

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
    raise NotImplementedError("TODO: Implementa sigmoid en starter.py")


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
    raise NotImplementedError("TODO: Implementa cross_encoder_rerank en starter.py")
