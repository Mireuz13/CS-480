"""Tests for #09 — Fix a Broken RAG System (reproducing silent production bugs)."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_009_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RawDocument = mod.RawDocument
ToyNeuralEncoder = mod.ToyNeuralEncoder
BrokenRAGPipeline = mod.BrokenRAGPipeline
masked_mean_pooling = mod.masked_mean_pooling
chunk_text_with_overlap = mod.chunk_text_with_overlap


def test_inference_enforces_eval_mode_so_embeddings_are_deterministic() -> None:
    """Bug 1: encoder left in train mode produces stochastic embeddings across calls."""
    encoder = ToyNeuralEncoder(dim=8, dropout_p=0.45, seed=7)
    pipeline = BrokenRAGPipeline(encoder=encoder)

    v1 = pipeline.encode_query("rotate jwt secret tokens now")
    v2 = pipeline.encode_query("rotate jwt secret tokens now")
    assert v1 == pytest.approx(v2, abs=1e-9)
    assert math.isclose(math.sqrt(sum(x * x for x in v1)), 1.0, rel_tol=1e-6)


def test_masked_mean_pooling_ignores_poisoned_pad_tokens_and_handles_all_zeros() -> None:
    """Bug 2: unmasked pooling gets hijacked by 10.0 noise in <pad> positions."""
    hidden = [[1.0, 0.0], [10.0, 10.0], [10.0, 10.0]]
    mask = [1, 0, 0]
    pooled = masked_mean_pooling(hidden, mask, normalize_l2=True)
    assert pooled == pytest.approx([1.0, 0.0], abs=1e-6)

    zero_pooled = masked_mean_pooling([[0.0, 0.0], [9.0, 9.0]], [1, 0], normalize_l2=True)
    assert zero_pooled == [0.0, 0.0]


def test_chunk_overlap_preserves_fact_across_chunk_boundary() -> None:
    """Bug 3: overlap=0 severs '400 USD limit' across chunk 0 and chunk 1."""
    text = "Policy rules state daily spending limit is 400 USD per corporate account holder"
    chunks = chunk_text_with_overlap(text, chunk_size_words=7, overlap_words=3)
    assert len(chunks) >= 2
    assert any("limit is 400 USD" in chunk for chunk in chunks)


def test_prefiltering_prevents_empty_results_under_heavy_public_noise() -> None:
    """Bug 4: post-filtering drops tenant='finanzas' when public noise fills global top-k."""
    pipeline = BrokenRAGPipeline(ToyNeuralEncoder(dim=8, dropout_p=0.3))
    docs = [
        RawDocument(f"pub_{i}", "public", "presupuesto anual finanzas auditadas trimestre")
        for i in range(6)
    ] + [
        RawDocument("fin_1", "finanzas", "presupuesto anual finanzas confidencial"),
        RawDocument("fin_2", "finanzas", "gasto caja menor aprobado"),
    ]
    pipeline.index_documents(docs, chunk_size_words=6, overlap_words=2)
    hits = pipeline.search("presupuesto anual finanzas", tenant="finanzas", top_k=2)

    assert len(hits) == 2
    assert all(hit.tenant == "finanzas" for hit in hits)
    assert any(hit.doc_id == "fin_1" for hit in hits)


def test_search_reorders_context_edges_for_lost_in_middle_mitigation() -> None:
    """With 4 hits sorted [best, second, third, fourth], U-order gives [best, third, fourth, second]."""
    pipeline = BrokenRAGPipeline(ToyNeuralEncoder(dim=8, dropout_p=0.0))
    docs = [
        RawDocument("d1", "acme", "alpha beta gamma delta"),
        RawDocument("d2", "acme", "alpha beta x y"),
        RawDocument("d3", "acme", "alpha z w q"),
        RawDocument("d4", "acme", "unrelated filler tokens"),
    ]
    pipeline.index_documents(docs, chunk_size_words=10, overlap_words=2)
    hits = pipeline.search("alpha beta gamma delta", tenant="acme", top_k=4)
    assert [h.doc_id for h in hits] == ["d1", "d3", "d4", "d2"]
    assert hits[0].doc_id == "d1"


def test_validation_guards() -> None:
    pipeline = BrokenRAGPipeline()
    with pytest.raises(ValueError):
        pipeline.search("  ", tenant="acme")
    with pytest.raises(ValueError):
        pipeline.search("ok", tenant="acme", top_k=-1)
    with pytest.raises(ValueError):
        chunk_text_with_overlap("a b c", chunk_size_words=3, overlap_words=3)
