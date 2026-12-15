"""Tests for MP3 Part 2 — Multi-stage Reranking & Retrieval Benchmark."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"mp03_p2_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
MetadataFilter = mod.MetadataFilter
BenchmarkDoc = mod.BenchmarkDoc
BenchmarkQuery = mod.BenchmarkQuery
PipelineConfig = mod.PipelineConfig
recall_at_k = mod.recall_at_k
reciprocal_rank = mod.reciprocal_rank
ndcg_at_k = mod.ndcg_at_k
stable_sigmoid = mod.stable_sigmoid
matches_filter = mod.matches_filter
colbert_maxsim = mod.colbert_maxsim
run_query_pipeline = mod.run_query_pipeline
evaluate_pipeline = mod.evaluate_pipeline
compare_pipelines = mod.compare_pipelines


class _MockCrossEncoder:
    def __init__(self, scores_by_prefix: dict[tuple[str, str], float]) -> None:
        self._scores = scores_by_prefix
        self.batch_sizes: list[int] = []

    def score_batch(self, query: str, passages: Sequence[str]) -> Sequence[float]:
        self.batch_sizes.append(len(passages))
        out: list[float] = []
        for p in passages:
            matched = -4.0
            for (q_sub, p_sub), val in self._scores.items():
                if q_sub in query and p_sub in p:
                    matched = val
                    break
            out.append(matched)
        return out


class _MockHyDEGenerator:
    def __init__(self, mapping: dict[str, list[str]]) -> None:
        self._mapping = mapping

    def generate(self, query: str) -> Sequence[str]:
        return self._mapping.get(query, [])


class _MockEmbedder:
    def __init__(self, mapping: dict[str, list[float]]) -> None:
        self._mapping = mapping

    def embed(self, text: str) -> Sequence[float]:
        return self._mapping[text]


def _build_fixture_corpus_and_queries() -> (
    tuple[list[BenchmarkDoc], list[BenchmarkQuery], _MockCrossEncoder, _MockHyDEGenerator, _MockEmbedder]
):
    # Tenant isolation distractors + lexical false friends + multi-token ColBERT winners
    corpus = [
        # Public noise closer in simple dense space to tenant queries
        BenchmarkDoc(
            doc_id="pub_noise_1",
            text="Public marketing FAQ about rate limits and tokens.",
            dense_embedding=(0.99, 0.05, 0.0),
            token_embeddings=((0.5, 0.5, 0.0), (0.5, 0.5, 0.0)),
            tenant="public",
            domain="docs",
            year=2025,
        ),
        BenchmarkDoc(
            doc_id="pub_noise_2",
            text="Old 2020 guide about JWT rotation and API keys.",
            dense_embedding=(0.95, 0.15, 0.0),
            token_embeddings=((0.4, 0.4, 0.0),),
            tenant="acme",
            domain="security",
            year=2020,
        ),
        # Q1: False lexical friend ranks #1 in dense/lexical, true answer ranks #3 until reranked!
        BenchmarkDoc(
            doc_id="q1_false_friend",
            text="Do not rotate JWT secret keys in legacy sandbox; retry backoff policy is unrelated.",
            dense_embedding=(0.96, 0.28, 0.0),
            token_embeddings=((0.55, 0.55, 0.1), (0.55, 0.55, 0.1)),
            tenant="acme",
            domain="security",
            year=2025,
        ),
        BenchmarkDoc(
            doc_id="q1_true_answer",
            text="Production procedure to revoke and reissue short-lived bearer credentials cleanly.",
            dense_embedding=(0.65, 0.76, 0.0),
            token_embeddings=((0.98, 0.05, 0.0), (0.05, 0.98, 0.0)),
            tenant="acme",
            domain="security",
            year=2025,
        ),
        # Q2: Conceptual query (OOM 137) helped by HyDE + ColBERT exact token peaks
        BenchmarkDoc(
            doc_id="q2_wrong_502",
            text="Gateway 502 status debugging checklist.",
            dense_embedding=(0.88, 0.47, 0.0),
            token_embeddings=((0.60, 0.60, 0.0), (0.50, 0.50, 0.0)),
            tenant="acme",
            domain="infra",
            year=2024,
        ),
        BenchmarkDoc(
            doc_id="q2_true_oom",
            text="Kubernetes cgroup OOMKilled SIGKILL memory limit remediation.",
            dense_embedding=(0.25, 0.97, 0.0),
            token_embeddings=((0.95, 0.02, 0.0), (0.02, 0.96, 0.0)),
            tenant="acme",
            domain="infra",
            year=2025,
        ),
        # Q3: Rare internal code ERR_KRONOS_91 where HyDE draft hallucinates; anchor saves it
        BenchmarkDoc(
            doc_id="q3_true_kronos",
            text="ERR_KRONOS_91 shard lease expired recovery playbook.",
            dense_embedding=(0.82, 0.57, 0.0),
            token_embeddings=((0.99, 0.0, 0.0), (0.0, 0.99, 0.0)),
            tenant="beta",
            domain="infra",
            year=2025,
        ),
        BenchmarkDoc(
            doc_id="q3_ssl_noise",
            text="Nginx SSL handshake timeout tuning.",
            dense_embedding=(0.0, 1.0, 0.0),
            token_embeddings=((0.4, 0.4, 0.4), (0.4, 0.4, 0.4)),
            tenant="beta",
            domain="infra",
            year=2025,
        ),
    ]

    queries = [
        BenchmarkQuery(
            query_id="q1",
            text="how to rotate jwt keys in production",
            dense_embedding=(0.94, 0.34, 0.0),
            token_embeddings=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
            relevance_grades={"q1_true_answer": 3.0},
            metadata_filter=MetadataFilter(tenant="acme", domain="security", min_year=2024),
        ),
        BenchmarkQuery(
            query_id="q2",
            text="container dies exit 137",
            dense_embedding=(0.86, 0.51, 0.0),
            token_embeddings=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
            relevance_grades={"q2_true_oom": 3.0},
            metadata_filter=MetadataFilter(tenant="acme", domain="infra", min_year=2024),
        ),
        BenchmarkQuery(
            query_id="q3",
            text="ERR_KRONOS_91 fix",
            dense_embedding=(1.0, 0.0, 0.0),
            token_embeddings=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
            relevance_grades={"q3_true_kronos": 2.0},
            metadata_filter=MetadataFilter(tenant="beta", domain="infra", min_year=2024),
        ),
    ]

    ce = _MockCrossEncoder(
        {
            ("rotate jwt", "revoke and reissue short-lived bearer"): 5.5,
            ("rotate jwt", "Do not rotate JWT secret keys"): -2.5,
            ("exit 137", "OOMKilled SIGKILL"): 6.0,
            ("exit 137", "502 status"): -1.5,
            ("ERR_KRONOS_91", "ERR_KRONOS_91 shard lease"): 5.0,
            ("ERR_KRONOS_91", "Nginx SSL handshake"): -4.0,
        }
    )
    hyde_gen = _MockHyDEGenerator(
        {
            "how to rotate jwt keys in production": ["rotate bearer credentials reissue jwt"],
            "container dies exit 137": ["OOMKilled cgroup memory exceeded"],
            "ERR_KRONOS_91 fix": ["hallucinated nginx ssl timeout"],
        }
    )
    embedder = _MockEmbedder(
        {
            "rotate bearer credentials reissue jwt": [0.70, 0.71, 0.0],
            "OOMKilled cgroup memory exceeded": [0.20, 0.98, 0.0],
            "hallucinated nginx ssl timeout": [0.0, 1.0, 0.0],
        }
    )
    return corpus, queries, ce, hyde_gen, embedder


def test_recall_at_k_deduplicates_duplicate_ids_and_handles_empty() -> None:
    assert math.isclose(recall_at_k(["d1", "d1", "d2"], {"d1", "d2"}, k=2), 0.5)
    assert math.isclose(recall_at_k(["d1", "d1", "d2"], {"d1", "d2"}, k=3), 1.0)
    assert recall_at_k(["d1"], set(), k=1) == 0.0


def test_reciprocal_rank_respects_cutoff_k_and_duplicates() -> None:
    assert math.isclose(reciprocal_rank(["x", "x", "rel"], {"rel"}, k=3), 1.0 / 3.0)
    assert reciprocal_rank(["x", "y", "rel"], {"rel"}, k=2) == 0.0
    assert math.isclose(reciprocal_rank(["rel"], {"rel"}, k=None), 1.0)


def test_ndcg_at_k_exact_formula_and_cheat_resistance() -> None:
    grades = {"a": 3.0, "b": 1.0}
    # Ideal order: ["a", "b"] => 1.0
    assert math.isclose(ndcg_at_k(["a", "b"], grades, k=2), 1.0, rel_tol=1e-6)
    # Duplicate ["a", "a"] must NOT gain extra credit for second "a"
    dcg_dup = (2.0**3 - 1.0) / math.log2(2)
    idcg = (2.0**3 - 1.0) / math.log2(2) + (2.0**1 - 1.0) / math.log2(3)
    assert math.isclose(ndcg_at_k(["a", "a"], grades, k=2), dcg_dup / idcg, rel_tol=1e-6)
    assert ndcg_at_k(["a"], {}, k=1) == 0.0


def test_metric_validation_raises_value_error() -> None:
    with pytest.raises(ValueError):
        recall_at_k(["a"], {"a"}, k=0)
    with pytest.raises(ValueError):
        recall_at_k(["a"], {"a"}, k=True)
    with pytest.raises(ValueError):
        reciprocal_rank(["a"], {"a"}, k=-1)
    with pytest.raises(ValueError):
        ndcg_at_k(["a"], {"a": -0.5}, k=2)


def test_stable_sigmoid_handles_extreme_logits() -> None:
    assert math.isclose(stable_sigmoid(0.0), 0.5, rel_tol=1e-9)
    assert stable_sigmoid(10_000.0) == 1.0
    assert stable_sigmoid(-10_000.0) == 0.0


def test_matches_filter_enforces_tenant_domain_and_year_bounds() -> None:
    doc = BenchmarkDoc("d1", "text", (1.0, 0.0), tenant="acme", domain="infra", year=2024)
    assert matches_filter(doc, None)
    assert matches_filter(doc, MetadataFilter(tenant="acme", min_year=2024, max_year=2025))
    assert not matches_filter(doc, MetadataFilter(tenant="beta"))
    assert not matches_filter(doc, MetadataFilter(domain="security"))
    assert not matches_filter(doc, MetadataFilter(min_year=2025))
    assert not matches_filter(doc, MetadataFilter(max_year=2023))


def test_colbert_maxsim_ignores_poisoned_pad_tokens() -> None:
    q = [[1.0, 0.0], [0.0, 1.0], [1.0, 0.0]]
    q_mask = [True, True, False]
    d = [[0.0, -1.0], [1.0, 0.0], [0.0, 1.0]]
    d_mask = [True, False, False]
    score = colbert_maxsim(q, d, query_mask=q_mask, doc_mask=d_mask)
    assert math.isclose(score, -1.0, rel_tol=1e-6)
    assert colbert_maxsim([], d) == 0.0


def test_prefilter_enforces_tenant_isolation_and_handles_empty_pool() -> None:
    corpus, queries, _, _, _ = _build_fixture_corpus_and_queries()
    cfg = PipelineConfig(name="dense_only", stage1_mode="dense_only", rerank_strategy="none", final_top_k=3)
    res = run_query_pipeline(queries[0], corpus, cfg)
    hit_ids = [h.doc_id for h in res.hits]
    assert "pub_noise_1" not in hit_ids
    assert "pub_noise_2" not in hit_ids

    empty_q = BenchmarkQuery(
        query_id="q_missing",
        text="anything",
        dense_embedding=(1.0, 0.0, 0.0),
        metadata_filter=MetadataFilter(tenant="nonexistent"),
    )
    empty_res = run_query_pipeline(empty_q, corpus, cfg)
    assert empty_res.hits == ()
    assert empty_res.reranker_calls == 0


def test_hyde_empty_draft_falls_back_cleanly() -> None:
    corpus, queries, _, _, embedder = _build_fixture_corpus_and_queries()
    empty_gen = _MockHyDEGenerator({})
    cfg = PipelineConfig(name="hyde", stage1_mode="hyde_hybrid", rerank_strategy="none", final_top_k=2)
    res = run_query_pipeline(
        queries[2],
        corpus,
        cfg,
        hyde_generator=empty_gen,
        embedder=embedder,
    )
    assert res.used_hyde_fallback is True
    assert res.hits[0].doc_id == "q3_true_kronos"


def test_cross_encoder_reranker_fixes_false_lexical_friend_and_respects_budget() -> None:
    corpus, queries, ce, _, _ = _build_fixture_corpus_and_queries()
    cfg = PipelineConfig(
        name="ce_capped",
        stage1_mode="hybrid_rrf",
        rerank_strategy="cross_encoder",
        stage1_top_n=2,
        final_top_k=1,
    )
    res = run_query_pipeline(queries[0], corpus, cfg, cross_encoder=ce)
    assert ce.batch_sizes == [2]
    assert res.reranker_calls == 2
    assert res.hits[0].doc_id == "q1_true_answer"
    assert math.isclose(res.mrr_at_k, 1.0)


def test_colbert_reranker_beats_dense_only_on_multi_concept_queries() -> None:
    corpus, queries, _, _, _ = _build_fixture_corpus_and_queries()
    cfg = PipelineConfig(
        name="colbert_rerank",
        stage1_mode="hybrid_rrf",
        rerank_strategy="colbert",
        stage1_top_n=5,
        final_top_k=1,
    )
    report = evaluate_pipeline(queries, corpus, cfg)
    assert math.isclose(report.mean_ndcg_at_k, 1.0, rel_tol=1e-6)
    assert math.isclose(report.mean_mrr_at_k, 1.0, rel_tol=1e-6)


def test_compare_pipelines_shows_rerankers_outperform_dense_baseline() -> None:
    corpus, queries, ce, hyde_gen, embedder = _build_fixture_corpus_and_queries()
    configs = [
        PipelineConfig(
            name="01_dense_only",
            stage1_mode="dense_only",
            rerank_strategy="none",
            stage1_top_n=5,
            final_top_k=1,
        ),
        PipelineConfig(
            name="02_hyde_hybrid",
            stage1_mode="hyde_hybrid",
            rerank_strategy="none",
            stage1_top_n=5,
            final_top_k=1,
            hyde_query_weight=0.5,
        ),
        PipelineConfig(
            name="03_hybrid_cross_encoder",
            stage1_mode="hybrid_rrf",
            rerank_strategy="cross_encoder",
            stage1_top_n=5,
            final_top_k=1,
        ),
        PipelineConfig(
            name="04_hybrid_colbert",
            stage1_mode="hybrid_rrf",
            rerank_strategy="colbert",
            stage1_top_n=5,
            final_top_k=1,
        ),
    ]
    reports = compare_pipelines(
        queries,
        corpus,
        configs,
        cross_encoder=ce,
        hyde_generator=hyde_gen,
        embedder=embedder,
    )
    by_name = {r.pipeline_name: r for r in reports}
    assert by_name["03_hybrid_cross_encoder"].mean_ndcg_at_k > by_name["01_dense_only"].mean_ndcg_at_k
    assert by_name["04_hybrid_colbert"].mean_ndcg_at_k > by_name["01_dense_only"].mean_ndcg_at_k
    assert math.isclose(by_name["03_hybrid_cross_encoder"].mean_mrr_at_k, 1.0)
    assert math.isclose(by_name["04_hybrid_colbert"].mean_mrr_at_k, 1.0)
    assert reports[-1].pipeline_name == "01_dense_only"


def test_invalid_configs_and_missing_cross_encoder_raise_value_error() -> None:
    corpus, queries, _, _, _ = _build_fixture_corpus_and_queries()
    with pytest.raises(ValueError):
        run_query_pipeline(
            queries[0],
            corpus,
            PipelineConfig(name="bad", stage1_mode="hybrid_rrf", rerank_strategy="cross_encoder"),
            cross_encoder=None,
        )
    with pytest.raises(ValueError):
        run_query_pipeline(queries[0], corpus, PipelineConfig(name="bad_k", final_top_k=0))
    with pytest.raises(ValueError):
        compare_pipelines(queries, corpus, [])
