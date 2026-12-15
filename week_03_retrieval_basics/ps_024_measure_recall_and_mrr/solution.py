"""Solución de referencia para #24: Measure Retrieval with Recall@k and MRR."""
from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

import numpy as np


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


def _validate_k(k: int, *, name: str = "k") -> int:
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError(f"`{name}` must be an integer >= 1, got {k!r}.")
    return k


def _unpack_item(item: QueryEvalItem) -> tuple[Sequence[str], AbstractSet[str]]:
    if isinstance(item, RetrievalQueryResult):
        return item.retrieved, item.relevant
    return item


def deduplicate_doc_ids(doc_ids: Sequence[str]) -> list[str]:
    """Elimina `doc_id`s duplicados preservando el orden de primera aparición."""
    seen: set[str] = set()
    unique: list[str] = []
    for doc_id in doc_ids:
        if not isinstance(doc_id, str):
            raise TypeError(f"Each `doc_id` must be a str, got {type(doc_id).__name__}.")
        if doc_id not in seen:
            seen.add(doc_id)
            unique.append(doc_id)
    return unique


def recall_at_k(
    retrieved: Sequence[str],
    relevant: AbstractSet[str],
    k: int,
) -> float:
    """Calcula `Recall@k` deduplicando `retrieved` antes de cortar los primeros `k`."""
    cutoff = _validate_k(k)
    if len(relevant) == 0:
        raise ValueError("`relevant` must be non-empty to compute Recall@k.")

    top_k_unique = deduplicate_doc_ids(retrieved)[:cutoff]
    hits = sum(1 for doc_id in top_k_unique if doc_id in relevant)
    return hits / len(relevant)


def reciprocal_rank(
    retrieved: Sequence[str],
    relevant: AbstractSet[str],
    k: int | None = None,
) -> float:
    """Calcula `1 / rank` del primer documento relevante en `unique(retrieved)[:k]`."""
    cutoff = _validate_k(k) if k is not None else None
    if len(relevant) == 0:
        raise ValueError("`relevant` must be non-empty to compute Reciprocal Rank.")

    unique_docs = deduplicate_doc_ids(retrieved)
    candidates = unique_docs if cutoff is None else unique_docs[:cutoff]
    for rank, doc_id in enumerate(candidates, start=1):
        if doc_id in relevant:
            return 1.0 / rank
    return 0.0


def mrr(
    queries_results: Sequence[QueryEvalItem],
    k: int | None = None,
) -> float:
    """Calcula el Mean Reciprocal Rank en NumPy omitiendo consultas sin relevantes."""
    if k is not None:
        _validate_k(k)

    rr_scores: list[float] = []
    for item in queries_results:
        retrieved, relevant = _unpack_item(item)
        if len(relevant) == 0:
            continue
        rr_scores.append(reciprocal_rank(retrieved, relevant, k=k))

    if not rr_scores:
        return 0.0
    arr = np.asarray(rr_scores, dtype=np.float64)
    return float(np.mean(arr))


def evaluate_retrieval(
    queries_results: Sequence[QueryEvalItem],
    k_values: Sequence[int] = (1, 3, 5, 10),
) -> RetrievalEvaluation:
    """Evalúa `Recall@k`, `MRR` y `MRR@k` agregados en NumPy sobre `queries_results`."""
    if len(k_values) == 0:
        raise ValueError("`k_values` must contain at least one integer >= 1.")
    unique_ks = sorted({_validate_k(k, name="k_values[]") for k in k_values})

    num_queries = len(queries_results)
    recall_buckets: dict[int, list[float]] = {k: [] for k in unique_ks}
    mrr_k_buckets: dict[int, list[float]] = {k: [] for k in unique_ks}
    full_rr_scores: list[float] = []
    skipped = 0

    for item in queries_results:
        retrieved, relevant = _unpack_item(item)
        if len(relevant) == 0:
            skipped += 1
            continue
        full_rr_scores.append(reciprocal_rank(retrieved, relevant, k=None))
        for k in unique_ks:
            recall_buckets[k].append(recall_at_k(retrieved, relevant, k=k))
            mrr_k_buckets[k].append(reciprocal_rank(retrieved, relevant, k=k))

    evaluated = len(full_rr_scores)
    if evaluated == 0:
        return RetrievalEvaluation(
            num_queries=num_queries,
            evaluated_queries=0,
            skipped_empty_relevant=skipped,
            recall_at_k={k: 0.0 for k in unique_ks},
            mrr=0.0,
            mrr_at_k={k: 0.0 for k in unique_ks},
        )

    recall_means = {
        k: float(np.mean(np.asarray(vals, dtype=np.float64)))
        for k, vals in recall_buckets.items()
    }
    mrr_k_means = {
        k: float(np.mean(np.asarray(vals, dtype=np.float64)))
        for k, vals in mrr_k_buckets.items()
    }
    mean_rr = float(np.mean(np.asarray(full_rr_scores, dtype=np.float64)))

    return RetrievalEvaluation(
        num_queries=num_queries,
        evaluated_queries=evaluated,
        skipped_empty_relevant=skipped,
        recall_at_k=recall_means,
        mrr=mean_rr,
        mrr_at_k=mrr_k_means,
    )
