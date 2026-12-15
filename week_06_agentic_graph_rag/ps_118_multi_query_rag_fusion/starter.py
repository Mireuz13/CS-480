"""#118 — Multi-Query RAG-Fusion in pure stdlib."""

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


def build_query_variants(
    original_query: str,
    rewrites: Sequence[str],
    *,
    max_queries: int = 4,
) -> list[str]:
    """Ensure original_query stays at index 0, dedupe normalized duplicates, cap length."""
    raise NotImplementedError("Implement deduplicated multi-query plan preserving original query.")


def fuse_rankings_rrf(
    ranked_lists: Sequence[tuple[str, Sequence[RankedCandidate]]],
    *,
    rrf_k: int = 60,
    top_k: int = 5,
) -> list[FusedDocument]:
    """Fuse ranked results per query using 1-based RRF without intra-list double counting."""
    raise NotImplementedError("Implement RRF fusion across query variants.")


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
    raise NotImplementedError("Implement end-to-end Multi-Query RAG-Fusion search.")
