"""MP3 Part 2: Multi-stage Reranking & Retrieval Benchmark."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from typing import Literal, Protocol

RerankStrategy = Literal["none", "cross_encoder", "colbert"]
Stage1Mode = Literal["dense_only", "hybrid_rrf", "hyde_hybrid"]


class CrossEncoderProtocol(Protocol):
    """Protocol for pairwise query-document cross-encoder scoring."""

    def score_batch(self, query: str, passages: Sequence[str]) -> Sequence[float]:
        """Return raw logit relevance scores aligned with ``passages``."""
        ...


class HyDEGeneratorProtocol(Protocol):
    """Protocol for generating hypothetical passages used by HyDE Stage-1 search."""

    def generate(self, query: str) -> Sequence[str]:
        """Return hypothetical answer drafts for ``query``."""
        ...


class QueryEmbedderProtocol(Protocol):
    """Protocol for embedding hypothetical text into the dense index space."""

    def embed(self, text: str) -> Sequence[float]:
        """Return dense embedding matching corpus vector dimension."""
        ...


@dataclass(frozen=True, slots=True)
class MetadataFilter:
    """Tenant and attribute pre-filter constraints."""

    tenant: str | None = None
    domain: str | None = None
    min_year: int | None = None
    max_year: int | None = None


@dataclass(frozen=True, slots=True)
class BenchmarkDoc:
    """Corpus entry supporting lexical, dense, and ColBERT late-interaction views."""

    doc_id: str
    text: str
    dense_embedding: tuple[float, ...]
    token_embeddings: tuple[tuple[float, ...], ...] = ()
    token_mask: tuple[bool, ...] | None = None
    tenant: str = "public"
    domain: str = "general"
    year: int = 2025


@dataclass(frozen=True, slots=True)
class BenchmarkQuery:
    """Evaluation query with dense/token representations and graded relevance."""

    query_id: str
    text: str
    dense_embedding: tuple[float, ...]
    token_embeddings: tuple[tuple[float, ...], ...] = ()
    token_mask: tuple[bool, ...] | None = None
    relevance_grades: dict[str, float] = field(default_factory=dict)
    metadata_filter: MetadataFilter | None = None


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    """Configuration for a complete retrieval + optional reranking pipeline."""

    name: str
    stage1_mode: Stage1Mode = "hybrid_rrf"
    rerank_strategy: RerankStrategy = "none"
    stage1_top_n: int = 10
    final_top_k: int = 3
    rrf_k: int = 60
    hyde_query_weight: float = 0.5
    cross_encoder_alpha: float = 0.85


@dataclass(frozen=True, slots=True)
class RankedHit:
    """Single document produced by a retrieval pipeline."""

    doc_id: str
    score: float
    stage1_score: float
    rerank_score: float | None = None


@dataclass(frozen=True, slots=True)
class QueryRunReport:
    """Execution trace and IR metrics for one query under one PipelineConfig."""

    query_id: str
    hits: tuple[RankedHit, ...]
    recall_at_k: float
    mrr_at_k: float
    ndcg_at_k: float
    reranker_calls: int
    used_hyde_fallback: bool


@dataclass(frozen=True, slots=True)
class BenchmarkReport:
    """Aggregated IR benchmark metrics across a suite of queries."""

    pipeline_name: str
    num_queries: int
    mean_recall_at_k: float
    mean_mrr_at_k: float
    mean_ndcg_at_k: float
    total_reranker_calls: int
    per_query: tuple[QueryRunReport, ...]


def recall_at_k(
    ranked_doc_ids: Sequence[str],
    relevant_doc_ids: AbstractSet[str],
    k: int,
) -> float:
    """Compute deduplicated Recall@k in [0.0, 1.0]."""
    raise NotImplementedError("Stage 1: Implement deduplicated recall_at_k.")


def reciprocal_rank(
    ranked_doc_ids: Sequence[str],
    relevant_doc_ids: AbstractSet[str],
    k: int | None = None,
) -> float:
    """Compute Reciprocal Rank@k (or full list if k is None) with deduplication."""
    raise NotImplementedError("Stage 1: Implement reciprocal_rank.")


def ndcg_at_k(
    ranked_doc_ids: Sequence[str],
    relevance_grades: Mapping[str, float],
    k: int,
) -> float:
    """Compute deduplicated NDCG@k using (2**rel - 1) / log2(rank + 1)."""
    raise NotImplementedError("Stage 1: Implement graded ndcg_at_k.")


def stable_sigmoid(logit: float) -> float:
    """Numerically stable logistic sigmoid avoiding overflow on extreme logits."""
    raise NotImplementedError("Stage 3: Implement numerically stable sigmoid.")


def matches_filter(doc: BenchmarkDoc, filt: MetadataFilter | None) -> bool:
    """Return True if ``doc`` satisfies all non-None constraints in ``filt``."""
    raise NotImplementedError("Stage 2: Implement strict metadata pre-filter matching.")


def colbert_maxsim(
    query_tokens: Sequence[Sequence[float]],
    doc_tokens: Sequence[Sequence[float]],
    *,
    query_mask: Sequence[bool] | None = None,
    doc_mask: Sequence[bool] | None = None,
) -> float:
    """Compute masked ColBERT MaxSim score between query and document token matrices."""
    raise NotImplementedError("Stage 3: Implement masked ColBERT MaxSim.")


def run_query_pipeline(
    query: BenchmarkQuery,
    corpus: Sequence[BenchmarkDoc],
    config: PipelineConfig,
    *,
    cross_encoder: CrossEncoderProtocol | None = None,
    hyde_generator: HyDEGeneratorProtocol | None = None,
    embedder: QueryEmbedderProtocol | None = None,
) -> QueryRunReport:
    """Run one configured retrieval + reranking pipeline on a single query."""
    raise NotImplementedError("Stage 2-4: Implement full query retrieval pipeline.")


def evaluate_pipeline(
    queries: Sequence[BenchmarkQuery],
    corpus: Sequence[BenchmarkDoc],
    config: PipelineConfig,
    *,
    cross_encoder: CrossEncoderProtocol | None = None,
    hyde_generator: HyDEGeneratorProtocol | None = None,
    embedder: QueryEmbedderProtocol | None = None,
) -> BenchmarkReport:
    """Evaluate a PipelineConfig across all queries and aggregate mean IR metrics."""
    raise NotImplementedError("Stage 4: Aggregate query reports into BenchmarkReport.")


def compare_pipelines(
    queries: Sequence[BenchmarkQuery],
    corpus: Sequence[BenchmarkDoc],
    configs: Sequence[PipelineConfig],
    *,
    cross_encoder: CrossEncoderProtocol | None = None,
    hyde_generator: HyDEGeneratorProtocol | None = None,
    embedder: QueryEmbedderProtocol | None = None,
) -> list[BenchmarkReport]:
    """Run and sort benchmark reports by (-mean_ndcg_at_k, -mean_mrr_at_k, pipeline_name)."""
    raise NotImplementedError("Stage 4: Compare and rank multiple pipeline configs.")
