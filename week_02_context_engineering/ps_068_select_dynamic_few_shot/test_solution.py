"""Suite determinista pytest para #68: Pick the Examples That Fit the Question.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
FewShotExample = mod.FewShotExample
ScoredExample = mod.ScoredExample
SelectionResult = mod.SelectionResult
OpenAIEmbeddingProvider = mod.OpenAIEmbeddingProvider
tokenize_lexical = mod.tokenize_lexical
cosine_similarity = mod.cosine_similarity
lexical_similarity = mod.lexical_similarity
estimate_example_tokens = mod.estimate_example_tokens
select_dynamic_few_shot = mod.select_dynamic_few_shot
format_few_shot_messages = mod.format_few_shot_messages


class DeterministicKeywordEmbeddingProvider:
    """Mock determinista que proyecta textos en 3 dimensiones semánticas (auth, sql, rate)."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            lower = text.lower()
            auth = 1.0 if any(w in lower for w in ("jwt", "token", "oauth", "auth", "login")) else 0.0
            sql = 1.0 if any(w in lower for w in ("postgres", "sql", "index", "query", "table")) else 0.0
            rate = 1.0 if any(w in lower for w in ("429", "backoff", "retry", "throttle")) else 0.0
            vectors.append([auth, sql, rate])
        return vectors


def test_lexical_and_cosine_similarity_basics() -> None:
    assert tokenize_lexical("HTTP 429: exponential backoff!") == [
        "http",
        "429",
        "exponential",
        "backoff",
    ]
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert cosine_similarity([0.0, 0.0], [1.0, 2.0]) == pytest.approx(0.0)
    assert lexical_similarity("HTTP 429 retry backoff", "HTTP 429 retry") > 0.7
    assert lexical_similarity("", "anything") == 0.0
    with pytest.raises(ValueError):
        cosine_similarity([1.0, 2.0], [1.0])


def test_selects_most_relevant_examples_lexically_and_respects_max_examples() -> None:
    examples = [
        FewShotExample("ex_sql", "Optimize slow PostgreSQL query index", "CREATE INDEX ..."),
        FewShotExample("ex_retry", "Handle HTTP 429 with exponential backoff", "sleep(2 ** attempt)"),
        FewShotExample("ex_retry2", "Retry HTTP 429 rate limit jitter", "sleep(base + jitter)"),
        FewShotExample("ex_css", "Center a div with CSS grid", "display: grid"),
    ]
    res = select_dynamic_few_shot(
        "How should I retry HTTP 429 rate limit with exponential backoff?",
        examples,
        token_budget=500,
        max_examples=2,
    )
    selected_ids = [item.example.example_id for item in res.selected]
    assert len(selected_ids) == 2
    assert set(selected_ids) == {"ex_retry", "ex_retry2"}
    assert res.total_tokens <= 500


def test_budget_packing_skips_oversized_candidate_with_continue() -> None:
    examples = [
        FewShotExample("e1", "retry http 429 exponential backoff", "ok1"),
        FewShotExample("e2", "retry http 429 exponential backoff " + ("verbose " * 40), "huge"),
        FewShotExample("e3", "retry http 429", "ok3"),
    ]
    e1_toks = estimate_example_tokens(examples[0])
    e3_toks = estimate_example_tokens(examples[2])
    budget = e1_toks + e3_toks + 2

    res = select_dynamic_few_shot(
        "retry http 429 exponential backoff",
        examples,
        token_budget=budget,
        max_examples=3,
    )
    selected_ids = [item.example.example_id for item in res.selected]
    assert selected_ids == ["e1", "e3"]
    assert res.skipped_over_budget == 1
    assert res.total_tokens <= budget


def test_deduplicates_by_id_and_normalized_content() -> None:
    examples = [
        FewShotExample("a1", "Parse JSON safely", "json.loads(s)"),
        FewShotExample("a1", "Different text same id", "ignored"),
        FewShotExample("a2", "  parse json safely  ", "  JSON.LOADS(S) "),
        FewShotExample("a3", "Parse JSON inside markdown fence", "strip fence then json.loads"),
    ]
    res = select_dynamic_few_shot(
        "Parse JSON safely from reply",
        examples,
        token_budget=500,
        max_examples=4,
    )
    selected_ids = [item.example.example_id for item in res.selected]
    assert selected_ids == ["a1", "a3"]
    assert res.skipped_duplicates == 2


def test_min_score_filters_unrelated_examples() -> None:
    examples = [
        FewShotExample("rel", "PostgreSQL deadlock resolution", "SET lock_timeout = '2s'"),
        FewShotExample("noise", "Bake sourdough bread at 230C", "Preheat oven"),
    ]
    res = select_dynamic_few_shot(
        "PostgreSQL deadlock fix",
        examples,
        token_budget=500,
        max_examples=4,
        min_score=0.25,
    )
    assert [item.example.example_id for item in res.selected] == ["rel"]
    assert res.skipped_low_score == 1


def test_injectable_embedding_provider_captures_semantic_match_without_word_overlap() -> None:
    examples = [
        FewShotExample("sem_auth", "Validate JWT login header", "verify_oauth_token()"),
        FewShotExample("sem_sql", "Rewrite slow table join", "EXPLAIN ANALYZE"),
    ]
    # Query usa "auth" sin compartir palabras literales ("jwt", "login", "header")
    res = select_dynamic_few_shot(
        "auth session flow",
        examples,
        token_budget=500,
        max_examples=1,
        embedding_provider=DeterministicKeywordEmbeddingProvider(),
    )
    assert len(res.selected) == 1
    assert res.selected[0].example.example_id == "sem_auth"
    assert res.selected[0].score == pytest.approx(1.0)


def test_mmr_diversity_avoids_near_duplicate_examples() -> None:
    examples = [
        FewShotExample("dup1", "python asyncio timeout gather retry", "use asyncio.wait_for"),
        FewShotExample("dup2", "python asyncio timeout gather retry task", "use asyncio.timeout"),
        FewShotExample("div", "python asyncio semaphore rate limit", "use asyncio.Semaphore"),
    ]
    # Sin diversidad: elige dup1 y dup2 (ambos de timeout)
    pure_rel = select_dynamic_few_shot(
        "python asyncio timeout gather",
        examples,
        token_budget=500,
        max_examples=2,
        diversity_lambda=None,
    )
    assert [i.example.example_id for i in pure_rel.selected] == ["dup1", "dup2"]

    # Con MMR balanceado: prefiere dup1 + div frente al redundante dup2
    diverse = select_dynamic_few_shot(
        "python asyncio timeout gather",
        examples,
        token_budget=500,
        max_examples=2,
        diversity_lambda=0.45,
    )
    assert [i.example.example_id for i in diverse.selected] == ["dup1", "div"]


def test_openai_embedding_provider_with_mock_transport_and_errors() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        # Retorna índices desordenados para verificar reordenamiento por `index`
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": [0.0, 1.0]},
                    {"index": 0, "embedding": [1.0, 0.0]},
                ]
            },
        )

    provider = OpenAIEmbeddingProvider(
        api_key="sk-emb",
        model="text-embedding-3-small",
        transport=httpx.MockTransport(handler),
    )
    vecs = provider.embed(["first", "second"])
    assert captured["url"] == "https://api.openai.com/v1/embeddings"
    assert captured["auth"] == "Bearer sk-emb"
    assert vecs == [[1.0, 0.0], [0.0, 1.0]]

    bad_provider = OpenAIEmbeddingProvider(
        api_key="sk-emb",
        transport=httpx.MockTransport(lambda req: httpx.Response(401, json={"error": "bad key"})),
    )
    with pytest.raises(ValueError):
        bad_provider.embed(["first"])


def test_format_few_shot_messages_and_input_validation() -> None:
    ex = FewShotExample("ex1", "2 + 2", "4")
    scored = ScoredExample(example=ex, score=0.9, tokens=estimate_example_tokens(ex))
    msgs = format_few_shot_messages("3 + 5", [scored], system_instruction="Be concise.")
    assert msgs == [
        {"role": "system", "content": "Be concise."},
        {"role": "user", "content": "2 + 2"},
        {"role": "assistant", "content": "4"},
        {"role": "user", "content": "3 + 5"},
    ]

    with pytest.raises(ValueError):
        select_dynamic_few_shot("   ", [ex], token_budget=100)
    with pytest.raises(ValueError):
        select_dynamic_few_shot("hi", [ex], token_budget=-1)
    with pytest.raises(ValueError):
        select_dynamic_few_shot("hi", [ex], token_budget=100, diversity_lambda=1.5)


def test_empty_or_zero_budget_returns_clean_empty_selection() -> None:
    ex = FewShotExample("e1", "hello", "world")
    res_empty = select_dynamic_few_shot("hello", [], token_budget=100)
    assert res_empty == SelectionResult(
        selected=(),
        total_tokens=0,
        skipped_over_budget=0,
        skipped_duplicates=0,
        skipped_low_score=0,
    )
    res_zero = select_dynamic_few_shot("hello", [ex, ex], token_budget=0)
    assert res_zero.selected == ()
    assert res_zero.skipped_duplicates == 1


@pytest.mark.live
def test_live_openai_few_shot_selection() -> None:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        pytest.skip("Set OPENAI_API_KEY to execute the live embeddings few-shot test.")

    provider = OpenAIEmbeddingProvider(api_key=api_key)
    examples = [
        FewShotExample("sql", "Speed up slow SQL query", "Add composite B-tree index"),
        FewShotExample("http", "Recover from HTTP 429 rate limit", "Use exponential backoff"),
        FewShotExample("cook", "Boil pasta al dente", "Cook 8 minutes in salted water"),
    ]
    res = select_dynamic_few_shot(
        "My API client gets throttled with Too Many Requests errors",
        examples,
        token_budget=300,
        max_examples=1,
        embedding_provider=provider,
    )
    assert len(res.selected) == 1
    assert res.selected[0].example.example_id == "http"
