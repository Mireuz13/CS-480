from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps023_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SemanticResponseCache = mod.SemanticResponseCache


class ConceptEmbedder:
    def embed(self, text: str) -> list[float]:
        low = text.lower()
        # Axes: [password_reset, billing_refund, caching]
        return [
            1.0 if ("password" in low or "reset" in low) else 0.0,
            1.0 if ("refund" in low or "invoice" in low) else 0.0,
            1.0 if ("cache" in low or "ttl" in low) else 0.0,
        ]


def test_semantic_hit_saves_model_call_and_isolates_namespaces() -> None:
    cache = SemanticResponseCache(ConceptEmbedder(), similarity_threshold=0.90, ttl_seconds=60.0)
    calls: list[str] = []

    def generate(q: str) -> str:
        calls.append(q)
        return f"ans:{q}"

    r1 = cache.lookup_or_generate("How to reset password?", "tenant_a", generate, now=10.0)
    assert r1.cache_hit is False
    # Paraphrase hits same tenant without calling model_fn
    r2 = cache.lookup_or_generate("password reset instructions", "tenant_a", generate, now=20.0)
    assert r2.cache_hit is True
    assert r2.response == "ans:How to reset password?"
    assert len(calls) == 1

    # Different tenant NEVER sees tenant_a cached answer!
    r3 = cache.lookup_or_generate("password reset instructions", "tenant_b", generate, now=25.0)
    assert r3.cache_hit is False
    assert len(calls) == 2

    # After TTL expires -> misses cleanly!
    r4 = cache.lookup_or_generate("password reset instructions", "tenant_a", generate, now=100.0)
    assert r4.cache_hit is False
    assert len(calls) == 3


def test_lru_capacity_eviction() -> None:
    cache = SemanticResponseCache(ConceptEmbedder(), max_entries=2, ttl_seconds=100.0)
    cache.lookup_or_generate("reset password", "t", lambda q: "p", now=1.0)
    cache.lookup_or_generate("billing refund", "t", lambda q: "r", now=2.0)
    # Touch password entry so billing becomes LRU
    assert cache.lookup_or_generate("reset password", "t", lambda q: "new", now=3.0).cache_hit is True
    # Insert cache ttl -> evicts LRU ("billing refund")!
    cache.lookup_or_generate("cache ttl", "t", lambda q: "c", now=4.0)
    assert cache.lookup_or_generate("billing refund", "t", lambda q: "r2", now=5.0).cache_hit is False


@pytest.mark.live
def test_live_embedding_cache_requires_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set for live semantic cache test")
