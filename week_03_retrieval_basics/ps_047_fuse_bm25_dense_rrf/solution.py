"""Solución de referencia para #47: Fuse BM25 and Dense Search With RRF."""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FusedResult:
    """Resultado fusionado mediante Reciprocal Rank Fusion."""

    doc_id: str
    rrf_score: float
    rank: int
    list_ranks: tuple[int | None, ...]


def _dedupe_ranking(ranking: Sequence[str]) -> list[str]:
    """Deduplica `doc_id`s preservando el orden de primera aparición."""
    seen: set[str] = set()
    unique: list[str] = []
    for doc_id in ranking:
        if not isinstance(doc_id, str) or not doc_id:
            raise ValueError(f"Each `doc_id` must be a non-empty str, got {doc_id!r}.")
        if doc_id not in seen:
            seen.add(doc_id)
            unique.append(doc_id)
    return unique


def _collapse_and_rank_scored(results: Sequence[tuple[str, float]]) -> list[str]:
    """Colapsa duplicados conservando máximo score y ordena por `(-score, doc_id)`."""
    best_scores: dict[str, float] = {}
    for doc_id, raw_score in results:
        if not isinstance(doc_id, str) or not doc_id:
            raise ValueError(f"Each `doc_id` must be a non-empty str, got {doc_id!r}.")
        if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
            raise ValueError(f"Score for {doc_id!r} must be numeric, got {raw_score!r}.")
        score = float(raw_score)
        if not math.isfinite(score):
            raise ValueError(f"Score for {doc_id!r} must be finite, got {raw_score!r}.")
        if doc_id not in best_scores or score > best_scores[doc_id]:
            best_scores[doc_id] = score

    ordered = sorted(best_scores.items(), key=lambda item: (-item[1], item[0]))
    return [doc_id for doc_id, _ in ordered]


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]],
    *,
    k: int = 60,
    weights: Sequence[float] | None = None,
    top_k: int | None = None,
) -> list[FusedResult]:
    """Fusiona múltiples listas rankeadas con RRF `sum(weight / (k + rank))` (1-based)."""
    if len(rankings) == 0:
        raise ValueError("`rankings` must contain at least one ranked list.")
    if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
        raise ValueError(f"`k` must be a positive integer, got {k!r}.")
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0):
        raise ValueError(f"`top_k` must be a non-negative integer or None, got {top_k!r}.")

    if weights is None:
        resolved_weights = [1.0] * len(rankings)
    else:
        if len(weights) != len(rankings):
            raise ValueError(
                f"`weights` length ({len(weights)}) must match `rankings` ({len(rankings)})."
            )
        resolved_weights = []
        for weight in weights:
            if (
                isinstance(weight, bool)
                or not isinstance(weight, (int, float))
                or not math.isfinite(weight)
                or weight < 0.0
            ):
                raise ValueError(f"Each weight must be finite and >= 0.0, got {weight!r}.")
            resolved_weights.append(float(weight))

    deduped_lists = [_dedupe_ranking(r) for r in rankings]
    if top_k == 0 or all(len(r) == 0 for r in deduped_lists):
        return []

    num_lists = len(deduped_lists)
    scores: dict[str, float] = defaultdict(float)
    positions: dict[str, list[int | None]] = {}

    for list_idx, (ranking, weight) in enumerate(
        zip(deduped_lists, resolved_weights, strict=True)
    ):
        for rank_1based, doc_id in enumerate(ranking, start=1):
            scores[doc_id] += weight / (k + rank_1based)
            if doc_id not in positions:
                positions[doc_id] = [None] * num_lists
            positions[doc_id][list_idx] = rank_1based

    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    limit = len(ordered) if top_k is None else min(top_k, len(ordered))
    return [
        FusedResult(
            doc_id=doc_id,
            rrf_score=score,
            rank=rank,
            list_ranks=tuple(positions[doc_id]),
        )
        for rank, (doc_id, score) in enumerate(ordered[:limit], start=1)
    ]


def fuse_bm25_and_dense(
    bm25_results: Sequence[tuple[str, float]],
    dense_results: Sequence[tuple[str, float]],
    *,
    k: int = 60,
    bm25_weight: float = 1.0,
    dense_weight: float = 1.0,
    top_k: int | None = None,
) -> list[FusedResult]:
    """Ordena resultados `(doc_id, score)` de BM25 y Denso y los fusiona con RRF."""
    bm25_ranking = _collapse_and_rank_scored(bm25_results)
    dense_ranking = _collapse_and_rank_scored(dense_results)
    return reciprocal_rank_fusion(
        [bm25_ranking, dense_ranking],
        k=k,
        weights=(bm25_weight, dense_weight),
        top_k=top_k,
    )


def naive_raw_sum_fusion(
    bm25_scores: Sequence[tuple[str, float]],
    dense_scores: Sequence[tuple[str, float]],
    *,
    top_k: int | None = None,
) -> list[tuple[str, float]]:
    """Baseline ingenuo (`bm25 + cosine`) que demuestra la falla por escalas sin calibrar."""
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0):
        raise ValueError(f"`top_k` must be a non-negative integer or None, got {top_k!r}.")

    totals: dict[str, float] = defaultdict(float)
    for source in (bm25_scores, dense_scores):
        best_in_source: dict[str, float] = {}
        for doc_id, raw_score in source:
            if not isinstance(doc_id, str) or not doc_id:
                raise ValueError(f"Each `doc_id` must be a non-empty str, got {doc_id!r}.")
            score = float(raw_score)
            if not math.isfinite(score):
                raise ValueError(f"Score for {doc_id!r} must be finite, got {raw_score!r}.")
            if doc_id not in best_in_source or score > best_in_source[doc_id]:
                best_in_source[doc_id] = score
        for doc_id, best in best_in_source.items():
            totals[doc_id] += best

    if top_k == 0:
        return []
    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return ordered if top_k is None else ordered[:top_k]
