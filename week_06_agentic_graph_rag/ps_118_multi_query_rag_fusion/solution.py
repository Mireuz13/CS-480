"""#118 — Multi-Query RAG-Fusion reference solution."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    """Single document entry returned for one query variant."""

    doc_id: str
    text: str
    base_score: float = 0.0


class QueryExpanderProtocol(Protocol):
    """Protocol for generating alternative query reformulations."""

    def expand(self, query: str, num_rewrites: int) -> Sequence[str]:
        """Return up to ``num_rewrites`` reformulations of ``query``."""
        ...


class SingleQueryRetrieverProtocol(Protocol):
    """Protocol executing one retrieval pass per query string."""

    def retrieve(self, query: str, top_k: int) -> Sequence[RankedCandidate]:
        """Return ranked candidate documents for ``query``."""
        ...


@dataclass(frozen=True, slots=True)
class FusedDocument:
    """Merged document with cumulative RRF score across query variants."""

    doc_id: str
    text: str
    rrf_score: float
    matched_queries: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RAGFusionResult:
    """Full output of Multi-Query RAG-Fusion."""

    queries_used: tuple[str, ...]
    hits: list[FusedDocument]


def _validate_positive_int(val: int, name: str) -> None:
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        raise ValueError(f"{name} must be a positive integer, got {val!r}")


def _validate_non_negative_int(val: int, name: str) -> None:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ValueError(f"{name} must be a non-negative integer, got {val!r}")


def _norm(text: str) -> str:
    return " ".join(text.strip().lower().split())


def build_query_variants(
    original_query: str,
    rewrites: Sequence[str],
    *,
    max_queries: int = 4,
) -> list[str]:
    """Ensure original_query stays at index 0, dedupe normalized duplicates, cap length."""
    if not isinstance(original_query, str) or not original_query.strip():
        raise ValueError("original_query must not be empty")
    _validate_positive_int(max_queries, "max_queries")

    cleaned_orig = " ".join(original_query.strip().split())
    variants = [cleaned_orig]
    seen = {_norm(cleaned_orig)}

    for raw in rewrites:
        if len(variants) >= max_queries:
            break
        if not isinstance(raw, str):
            continue
        cleaned = " ".join(raw.strip().split())
        if not cleaned:
            continue
        key = _norm(cleaned)
        if key in seen:
            continue
        seen.add(key)
        variants.append(cleaned)

    return variants


def fuse_rankings_rrf(
    ranked_lists: Sequence[tuple[str, Sequence[RankedCandidate]]],
    *,
    rrf_k: int = 60,
    top_k: int = 5,
) -> list[FusedDocument]:
    """Fuse ranked results per query using 1-based RRF without intra-list double counting."""
    _validate_positive_int(rrf_k, "rrf_k")
    _validate_non_negative_int(top_k, "top_k")
    if top_k == 0 or not ranked_lists:
        return []

    scores: dict[str, float] = {}
    texts: dict[str, str] = {}
    matched_by_doc: dict[str, list[str]] = {}

    for query_label, candidates in ranked_lists:
        seen_in_query: set[str] = set()
        rank = 0
        for cand in candidates:
            if cand.doc_id in seen_in_query:
                continue
            seen_in_query.add(cand.doc_id)
            rank += 1
            scores[cand.doc_id] = scores.get(cand.doc_id, 0.0) + (1.0 / (rrf_k + rank))
            texts.setdefault(cand.doc_id, cand.text)
            matched_by_doc.setdefault(cand.doc_id, []).append(query_label)

    fused = [
        FusedDocument(
            doc_id=doc_id,
            text=texts[doc_id],
            rrf_score=score,
            matched_queries=tuple(matched_by_doc[doc_id]),
        )
        for doc_id, score in scores.items()
    ]
    fused.sort(key=lambda d: (-d.rrf_score, -len(d.matched_queries), d.doc_id))
    return fused[:top_k]


def rag_fusion_search(
    query: str,
    expander: QueryExpanderProtocol,
    retriever: SingleQueryRetrieverProtocol,
    *,
    max_queries: int = 4,
    per_query_top_k: int = 10,
    final_top_k: int = 5,
    rrf_k: int = 60,
) -> RAGFusionResult:
    """Expand query into multiple perspectives, retrieve each, and fuse rankings via RRF."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    _validate_positive_int(max_queries, "max_queries")
    _validate_positive_int(per_query_top_k, "per_query_top_k")
    _validate_non_negative_int(final_top_k, "final_top_k")
    _validate_positive_int(rrf_k, "rrf_k")

    cleaned = " ".join(query.strip().split())
    if final_top_k == 0:
        return RAGFusionResult(queries_used=(cleaned,), hits=[])

    raw_rewrites = (
        expander.expand(cleaned, max_queries - 1) if max_queries > 1 else []
    )
    variants = build_query_variants(cleaned, raw_rewrites, max_queries=max_queries)

    ranked_lists = [
        (variant, retriever.retrieve(variant, per_query_top_k))
        for variant in variants
    ]
    hits = fuse_rankings_rrf(ranked_lists, rrf_k=rrf_k, top_k=final_top_k)
    return RAGFusionResult(queries_used=tuple(variants), hits=hits)
