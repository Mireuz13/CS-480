"""MP3 Part 2: Multi-stage Reranking & Retrieval Benchmark reference solution."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from typing import Literal, Protocol

RerankStrategy = Literal["none", "cross_encoder", "colbert"]
Stage1Mode = Literal["dense_only", "hybrid_rrf", "hyde_hybrid"]

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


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


def _validate_positive_int(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer, got {value!r}")


def _dedupe_preserve_order(doc_ids: Sequence[str], limit: int | None = None) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for doc_id in doc_ids:
        if doc_id not in seen:
            seen.add(doc_id)
            unique.append(doc_id)
            if limit is not None and len(unique) >= limit:
                break
    return unique


def recall_at_k(
    ranked_doc_ids: Sequence[str],
    relevant_doc_ids: AbstractSet[str],
    k: int,
) -> float:
    """Compute deduplicated Recall@k within top-k slots in [0.0, 1.0]."""
    _validate_positive_int(k, "k")
    if not relevant_doc_ids:
        return 0.0
    top_ids = _dedupe_preserve_order(ranked_doc_ids[:k])
    hits = sum(1 for doc_id in top_ids if doc_id in relevant_doc_ids)
    return hits / len(relevant_doc_ids)


def reciprocal_rank(
    ranked_doc_ids: Sequence[str],
    relevant_doc_ids: AbstractSet[str],
    k: int | None = None,
) -> float:
    """Compute Reciprocal Rank@k (or full list if k is None) ignoring duplicates."""
    if k is not None:
        _validate_positive_int(k, "k")
    if not relevant_doc_ids:
        return 0.0
    window = ranked_doc_ids[:k] if k is not None else ranked_doc_ids
    seen: set[str] = set()
    for idx, doc_id in enumerate(window, start=1):
        if doc_id in seen:
            continue
        seen.add(doc_id)
        if doc_id in relevant_doc_ids:
            return 1.0 / idx
    return 0.0


def ndcg_at_k(
    ranked_doc_ids: Sequence[str],
    relevance_grades: Mapping[str, float],
    k: int,
) -> float:
    """Compute deduplicated NDCG@k using (2**rel - 1) / log2(rank + 1)."""
    _validate_positive_int(k, "k")
    for doc_id, grade in relevance_grades.items():
        if isinstance(grade, bool) or not math.isfinite(grade) or grade < 0.0:
            raise ValueError(
                f"Relevance grade for {doc_id!r} must be finite and >= 0, got {grade!r}"
            )
    if not relevance_grades:
        return 0.0

    positive_grades = sorted(
        (float(g) for g in relevance_grades.values() if g > 0.0),
        reverse=True,
    )[:k]
    if not positive_grades:
        return 0.0

    idcg: float = sum(
        float(2.0**grade - 1.0) / math.log2(idx + 2)
        for idx, grade in enumerate(positive_grades)
    )
    if idcg == 0.0:
        return 0.0

    seen: set[str] = set()
    dcg: float = 0.0
    for idx, doc_id in enumerate(ranked_doc_ids[:k]):
        if doc_id in seen:
            continue
        seen.add(doc_id)
        grade = float(relevance_grades.get(doc_id, 0.0))
        if grade > 0.0:
            dcg += float(2.0**grade - 1.0) / math.log2(idx + 2)
    return float(dcg / idcg)


def stable_sigmoid(logit: float) -> float:
    """Numerically stable logistic sigmoid avoiding overflow on extreme logits."""
    val = float(logit)
    if val >= 0.0:
        return 1.0 / (1.0 + math.exp(-val))
    exp_val = math.exp(val)
    return exp_val / (1.0 + exp_val)


def matches_filter(doc: BenchmarkDoc, filt: MetadataFilter | None) -> bool:
    """Return True if ``doc`` satisfies all non-None constraints in ``filt``."""
    if filt is None:
        return True
    if filt.tenant is not None and doc.tenant != filt.tenant:
        return False
    if filt.domain is not None and doc.domain != filt.domain:
        return False
    if filt.min_year is not None and doc.year < filt.min_year:
        return False
    if filt.max_year is not None and doc.year > filt.max_year:
        return False
    return True


def _l2_normalize(vec: Sequence[float]) -> list[float]:
    if not vec:
        return []
    floats = [float(x) for x in vec]
    norm = math.sqrt(sum(x * x for x in floats))
    if norm == 0.0:
        return [0.0 for _ in floats]
    return [x / norm for x in floats]


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError(f"Embedding dimension mismatch: {len(a)} != {len(b)}")
    if not a:
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b, strict=True):
        fx, fy = float(x), float(y)
        dot += fx * fy
        na += fx * fx
        nb += fy * fy
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (math.sqrt(na) * math.sqrt(nb))))


def colbert_maxsim(
    query_tokens: Sequence[Sequence[float]],
    doc_tokens: Sequence[Sequence[float]],
    *,
    query_mask: Sequence[bool] | None = None,
    doc_mask: Sequence[bool] | None = None,
) -> float:
    """Compute masked ColBERT MaxSim score between query and document token matrices."""
    if query_mask is not None and len(query_mask) != len(query_tokens):
        raise ValueError("query_mask length must match query_tokens length")
    if doc_mask is not None and len(doc_mask) != len(doc_tokens):
        raise ValueError("doc_mask length must match doc_tokens length")
    if not query_tokens or not doc_tokens:
        return 0.0

    q_dim = len(query_tokens[0])
    d_dim = len(doc_tokens[0])
    if q_dim != d_dim:
        raise ValueError(f"Token embedding dimension mismatch: {q_dim} != {d_dim}")

    active_q = [
        _l2_normalize(vec)
        for i, vec in enumerate(query_tokens)
        if query_mask is None or query_mask[i]
    ]
    active_d = [
        _l2_normalize(vec)
        for j, vec in enumerate(doc_tokens)
        if doc_mask is None or doc_mask[j]
    ]
    if not active_q or not active_d:
        return 0.0

    total = 0.0
    for q_vec in active_q:
        best = max(
            sum(qx * dx for qx, dx in zip(q_vec, d_vec, strict=True))
            for d_vec in active_d
        )
        total += max(-1.0, min(1.0, best))
    return total


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _bm25_like_scores(query_text: str, docs: Sequence[BenchmarkDoc]) -> dict[str, float]:
    """Compute deterministic BM25-style lexical relevance over pre-filtered docs."""
    q_tokens = _tokenize(query_text)
    if not q_tokens or not docs:
        return {doc.doc_id: 0.0 for doc in docs}

    doc_tokens = [_tokenize(doc.text) for doc in docs]
    avg_dl = sum(len(toks) for toks in doc_tokens) / len(docs) or 1.0
    num_docs = len(docs)
    df: Counter[str] = Counter()
    for toks in doc_tokens:
        df.update(set(toks))

    k1 = 1.5
    b = 0.75
    scores: dict[str, float] = {}
    unique_q = list(dict.fromkeys(q_tokens))
    for doc, toks in zip(docs, doc_tokens, strict=True):
        tf = Counter(toks)
        dl = len(toks) or 1
        score = 0.0
        for term in unique_q:
            freq = tf.get(term, 0)
            if freq == 0:
                continue
            idf = math.log(1.0 + (num_docs - df[term] + 0.5) / (df[term] + 0.5))
            denom = freq + k1 * (1.0 - b + b * (dl / avg_dl))
            score += idf * ((freq * (k1 + 1.0)) / denom)
        scores[doc.doc_id] = score
    return scores


def _build_hyde_vector(
    query: BenchmarkQuery,
    query_weight: float,
    hyde_generator: HyDEGeneratorProtocol | None,
    embedder: QueryEmbedderProtocol | None,
) -> tuple[list[float], bool]:
    q_unit = _l2_normalize(query.dense_embedding)
    if hyde_generator is None or embedder is None or query_weight == 1.0:
        return q_unit, True

    drafts = [
        d.strip()
        for d in hyde_generator.generate(query.text)
        if isinstance(d, str) and d.strip()
    ]
    if not drafts:
        return q_unit, True

    dim = len(q_unit)
    draft_vecs: list[list[float]] = []
    for draft in drafts:
        raw = embedder.embed(draft)
        if len(raw) != dim:
            raise ValueError(f"HyDE embedding dimension mismatch: {len(raw)} != {dim}")
        unit = _l2_normalize(raw)
        if any(v != 0.0 for v in unit):
            draft_vecs.append(unit)

    if not draft_vecs:
        return q_unit, True

    centroid = _l2_normalize(
        [sum(v[i] for v in draft_vecs) / len(draft_vecs) for i in range(dim)]
    )
    if all(v == 0.0 for v in centroid):
        return q_unit, True

    blended = _l2_normalize(
        [
            query_weight * q_val + (1.0 - query_weight) * c_val
            for q_val, c_val in zip(q_unit, centroid, strict=True)
        ]
    )
    if all(v == 0.0 for v in blended):
        return q_unit, True
    return blended, False


def _validate_config(config: PipelineConfig) -> None:
    _validate_positive_int(config.stage1_top_n, "stage1_top_n")
    _validate_positive_int(config.final_top_k, "final_top_k")
    _validate_positive_int(config.rrf_k, "rrf_k")
    if isinstance(config.hyde_query_weight, bool) or not (0.0 <= config.hyde_query_weight <= 1.0):
        raise ValueError("hyde_query_weight must be in [0.0, 1.0]")
    if isinstance(config.cross_encoder_alpha, bool) or not (0.0 <= config.cross_encoder_alpha <= 1.0):
        raise ValueError("cross_encoder_alpha must be in [0.0, 1.0]")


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
    _validate_config(config)
    eligible = [doc for doc in corpus if matches_filter(doc, query.metadata_filter)]
    relevant_set = {doc_id for doc_id, grade in query.relevance_grades.items() if grade > 0.0}

    used_hyde_fallback = False
    if not eligible:
        return QueryRunReport(
            query_id=query.query_id,
            hits=(),
            recall_at_k=0.0,
            mrr_at_k=0.0,
            ndcg_at_k=0.0,
            reranker_calls=0,
            used_hyde_fallback=(config.stage1_mode == "hyde_hybrid"),
        )

    if config.stage1_mode == "hyde_hybrid":
        search_vec, used_hyde_fallback = _build_hyde_vector(
            query, config.hyde_query_weight, hyde_generator, embedder
        )
    else:
        search_vec = _l2_normalize(query.dense_embedding)

    dense_scores = {doc.doc_id: _cosine(search_vec, doc.dense_embedding) for doc in eligible}
    if config.stage1_mode == "dense_only":
        stage1_ranked = sorted(
            eligible,
            key=lambda d: (-dense_scores[d.doc_id], d.doc_id),
        )[: config.stage1_top_n]
        stage1_scores = {doc.doc_id: dense_scores[doc.doc_id] for doc in stage1_ranked}
    else:
        lex_scores = _bm25_like_scores(query.text, eligible)
        dense_order = sorted(eligible, key=lambda d: (-dense_scores[d.doc_id], d.doc_id))
        lex_order = sorted(eligible, key=lambda d: (-lex_scores[d.doc_id], d.doc_id))
        rrf_scores: dict[str, float] = {doc.doc_id: 0.0 for doc in eligible}
        for rank, doc in enumerate(dense_order, start=1):
            rrf_scores[doc.doc_id] += 1.0 / (config.rrf_k + rank)
        for rank, doc in enumerate(lex_order, start=1):
            if lex_scores[doc.doc_id] > 0.0:
                rrf_scores[doc.doc_id] += 1.0 / (config.rrf_k + rank)
        stage1_ranked = sorted(
            eligible,
            key=lambda d: (-rrf_scores[d.doc_id], -dense_scores[d.doc_id], d.doc_id),
        )[: config.stage1_top_n]
        stage1_scores = {doc.doc_id: rrf_scores[doc.doc_id] for doc in stage1_ranked}

    reranker_calls = 0
    hits: list[RankedHit] = []
    if config.rerank_strategy == "none":
        hits = [
            RankedHit(
                doc_id=doc.doc_id,
                score=stage1_scores[doc.doc_id],
                stage1_score=stage1_scores[doc.doc_id],
                rerank_score=None,
            )
            for doc in stage1_ranked
        ]
    elif config.rerank_strategy == "cross_encoder":
        if cross_encoder is None:
            raise ValueError("cross_encoder must be provided when rerank_strategy='cross_encoder'")
        passages = [doc.text for doc in stage1_ranked]
        logits = list(cross_encoder.score_batch(query.text, passages))
        if len(logits) != len(stage1_ranked):
            raise ValueError("cross_encoder.score_batch returned mismatched count")
        reranker_calls = len(stage1_ranked)
        max_s1 = max(stage1_scores.values()) if stage1_scores else 1.0
        norm_div = max_s1 if max_s1 > 0.0 else 1.0
        for doc, logit in zip(stage1_ranked, logits, strict=True):
            ce_prob = stable_sigmoid(logit)
            s1_norm = max(0.0, stage1_scores[doc.doc_id] / norm_div)
            blended = (
                config.cross_encoder_alpha * ce_prob
                + (1.0 - config.cross_encoder_alpha) * s1_norm
            )
            hits.append(
                RankedHit(
                    doc_id=doc.doc_id,
                    score=blended,
                    stage1_score=stage1_scores[doc.doc_id],
                    rerank_score=ce_prob,
                )
            )
        hits.sort(key=lambda h: (-h.score, -h.stage1_score, h.doc_id))
    elif config.rerank_strategy == "colbert":
        reranker_calls = len(stage1_ranked)
        for doc in stage1_ranked:
            ms_score = colbert_maxsim(
                query.token_embeddings,
                doc.token_embeddings,
                query_mask=query.token_mask,
                doc_mask=doc.token_mask,
            )
            hits.append(
                RankedHit(
                    doc_id=doc.doc_id,
                    score=ms_score,
                    stage1_score=stage1_scores[doc.doc_id],
                    rerank_score=ms_score,
                )
            )
        hits.sort(key=lambda h: (-h.score, -h.stage1_score, h.doc_id))
    else:
        raise ValueError(f"Unsupported rerank_strategy: {config.rerank_strategy!r}")

    final_hits = tuple(hits[: config.final_top_k])
    ranked_ids = [h.doc_id for h in final_hits]
    return QueryRunReport(
        query_id=query.query_id,
        hits=final_hits,
        recall_at_k=recall_at_k(ranked_ids, relevant_set, config.final_top_k),
        mrr_at_k=reciprocal_rank(ranked_ids, relevant_set, config.final_top_k),
        ndcg_at_k=ndcg_at_k(ranked_ids, query.relevance_grades, config.final_top_k),
        reranker_calls=reranker_calls,
        used_hyde_fallback=used_hyde_fallback,
    )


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
    _validate_config(config)
    if not queries:
        raise ValueError("queries must not be empty")

    reports = tuple(
        run_query_pipeline(
            query,
            corpus,
            config,
            cross_encoder=cross_encoder,
            hyde_generator=hyde_generator,
            embedder=embedder,
        )
        for query in queries
    )
    n = len(reports)
    return BenchmarkReport(
        pipeline_name=config.name,
        num_queries=n,
        mean_recall_at_k=sum(r.recall_at_k for r in reports) / n,
        mean_mrr_at_k=sum(r.mrr_at_k for r in reports) / n,
        mean_ndcg_at_k=sum(r.ndcg_at_k for r in reports) / n,
        total_reranker_calls=sum(r.reranker_calls for r in reports),
        per_query=reports,
    )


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
    if not configs:
        raise ValueError("configs must not be empty")
    reports = [
        evaluate_pipeline(
            queries,
            corpus,
            cfg,
            cross_encoder=cross_encoder,
            hyde_generator=hyde_generator,
            embedder=embedder,
        )
        for cfg in configs
    ]
    reports.sort(key=lambda r: (-r.mean_ndcg_at_k, -r.mean_mrr_at_k, r.pipeline_name))
    return reports
