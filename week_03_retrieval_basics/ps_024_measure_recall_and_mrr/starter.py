"""#24: Measure Retrieval with Recall@k and MRR (ps_024_measure_recall_and_mrr).

Semana: week_03_retrieval_basics
Modo: implement | Stack: numpy | Dificultad: medium

Implementa las funciones y estructuras públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_03_retrieval_basics/ps_024_measure_recall_and_mrr/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RetrievalQueryResult:
    """Par `(retrieved, relevant)` para evaluar una consulta de recuperación."""

    retrieved: Sequence[str]
    relevant: AbstractSet[str]


@dataclass(frozen=True, slots=True)
class RetrievalEvaluation:
    """Resumen cuantitativo agregado sobre un conjunto de consultas."""

    num_queries: int
    evaluated_queries: int
    skipped_empty_relevant: int
    recall_at_k: dict[int, float]
    mrr: float
    mrr_at_k: dict[int, float]


QueryEvalItem = RetrievalQueryResult | tuple[Sequence[str], AbstractSet[str]]


def deduplicate_doc_ids(doc_ids: Sequence[str]) -> list[str]:
    """Elimina `doc_id`s duplicados preservando el orden de primera aparición."""
    raise NotImplementedError("TODO: Implementa deduplicate_doc_ids en starter.py")


def recall_at_k(
    retrieved: Sequence[str],
    relevant: AbstractSet[str],
    k: int,
) -> float:
    """Calcula `Recall@k = |unique(retrieved)[:k] ∩ relevant| / |relevant|`.

    Reglas:
    - Valida `k >= 1` (`ValueError` si `k <= 0` o no es entero).
    - Valida `len(relevant) > 0` (`ValueError` si está vacío).
    - Deduplica `retrieved` preservando el orden antes de cortar `[:k]`.
    """
    raise NotImplementedError("TODO: Implementa recall_at_k en starter.py")


def reciprocal_rank(
    retrieved: Sequence[str],
    relevant: AbstractSet[str],
    k: int | None = None,
) -> float:
    """Calcula el Reciprocal Rank (`1 / rank_1`) del primer documento relevante.

    Reglas:
    - Valida `k >= 1` si se proporciona `k`.
    - Valida `len(relevant) > 0`.
    - Deduplica `retrieved` preservando el orden antes de truncar a `[:k]`.
    - Se detiene en el primer acierto (nunca suma múltiples aciertos).
    """
    raise NotImplementedError("TODO: Implementa reciprocal_rank en starter.py")


def mrr(
    queries_results: Sequence[QueryEvalItem],
    k: int | None = None,
) -> float:
    """Calcula el Mean Reciprocal Rank promedio en NumPy sobre consultas válidas.

    Consultas con `relevant` vacío se omiten del promedio; si no quedan consultas
    evaluables, retorna `0.0`.
    """
    raise NotImplementedError("TODO: Implementa mrr en starter.py")


def evaluate_retrieval(
    queries_results: Sequence[QueryEvalItem],
    k_values: Sequence[int] = (1, 3, 5, 10),
) -> RetrievalEvaluation:
    """Evalúa `Recall@k`, `MRR` y `MRR@k` agregados en NumPy sobre `queries_results`.

    Raises:
        ValueError: Si `k_values` está vacío o algún `k < 1`.
    """
    raise NotImplementedError("TODO: Implementa evaluate_retrieval en starter.py")
