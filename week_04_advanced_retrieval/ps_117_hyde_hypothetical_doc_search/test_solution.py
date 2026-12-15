"""Tests for #117 — HyDE (Hypothetical Document Embeddings)."""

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
    module_name = f"ps_117_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
IndexedDoc = mod.IndexedDoc
l2_normalize = mod.l2_normalize
cosine_similarity = mod.cosine_similarity
build_hyde_query_vector = mod.build_hyde_query_vector
hyde_search = mod.hyde_search


class _DictEmbedder:
    def __init__(self, table: dict[str, list[float]]) -> None:
        self._table = table

    def embed(self, text: str) -> Sequence[float]:
        return self._table[text]


class _StaticGenerator:
    def __init__(self, outputs: list[str]) -> None:
        self._outputs = outputs
        self.calls: list[tuple[str, int]] = []

    def generate(self, query: str, num_docs: int) -> Sequence[str]:
        self.calls.append((query, num_docs))
        return self._outputs[:num_docs]


def test_l2_normalize_unit_norm_and_zero_vector_safety() -> None:
    unit = l2_normalize([3.0, 4.0])
    assert math.isclose(unit[0], 0.6, rel_tol=1e-6)
    assert math.isclose(unit[1], 0.8, rel_tol=1e-6)
    assert math.isclose(math.sqrt(sum(v * v for v in unit)), 1.0, rel_tol=1e-6)
    assert l2_normalize([0.0, 0.0, 0.0]) == [0.0, 0.0, 0.0]


def test_hyde_re_normalizes_and_anchors_against_orthogonal_hallucination() -> None:
    """Matches Slide 5 sanity check: rare entity anchor rescues real doc."""
    query = "ERR_ZETA_9"
    draft = "Generic TLS handshake timeout documentation."
    embedder = _DictEmbedder({query: [1.0, 0.0], draft: [0.0, 1.0]})
    generator = _StaticGenerator([draft])
    corpus = [
        IndexedDoc("doc_real", "ERR_ZETA_9 recovery handbook.", (0.8, 0.6), {"kind": "real"}),
        IndexedDoc("doc_hallucinated", "TLS handshake tuning.", (0.0, 1.0), {"kind": "real"}),
    ]

    result = hyde_search(
        query,
        corpus,
        generator,
        embedder,
        top_k=2,
        num_hypothetical_docs=1,
        query_weight=0.5,
    )

    assert not result.used_fallback
    assert result.hypothetical_docs == (draft,)
    norm = math.sqrt(sum(v * v for v in result.search_vector))
    assert math.isclose(norm, 1.0, rel_tol=1e-6)
    assert [hit.doc_id for hit in result.hits] == ["doc_real", "doc_hallucinated"]
    assert math.isclose(result.hits[0].score, (0.8 + 0.6) / math.sqrt(2.0), rel_tol=1e-5)
    assert math.isclose(result.hits[1].score, 1.0 / math.sqrt(2.0), rel_tol=1e-5)
    assert all(hit.text != draft for hit in result.hits)


def test_hyde_multiple_hypothetical_docs_bridge_vocabulary_gap() -> None:
    query = "contenedor muere 137"
    draft1 = "OOMKilled SIGKILL cgroup limit exceeded"
    draft2 = "Container killed due to memory limit exit code 137"
    embedder = _DictEmbedder(
        {
            query: [0.95, 0.31],
            draft1: [0.20, 0.98],
            draft2: [0.10, 0.99],
        }
    )
    generator = _StaticGenerator([draft1, draft2])
    corpus = [
        IndexedDoc("doc_oom", "Kubernetes cgroup OOMKilled runbook", (0.12, 0.99)),
        IndexedDoc("doc_wrong", "HTTP 502 gateway error guide", (0.98, 0.20)),
    ]

    result = hyde_search(
        query,
        corpus,
        generator,
        embedder,
        top_k=2,
        num_hypothetical_docs=2,
        query_weight=0.25,
    )

    assert not result.used_fallback
    assert result.hits[0].doc_id == "doc_oom"
    assert result.hits[0].score > result.hits[1].score


def test_hyde_falls_back_cleanly_on_empty_or_zero_norm_hypothetical_docs() -> None:
    query = "restart daemon"
    embedder = _DictEmbedder(
        {
            query: [3.0, 0.0],
            "zero": [0.0, 0.0],
        }
    )

    vec_empty, fb_empty = build_hyde_query_vector(query, ["", "   "], embedder, query_weight=0.4)
    assert fb_empty is True
    assert vec_empty == [1.0, 0.0]

    vec_zero, fb_zero = build_hyde_query_vector(query, ["zero"], embedder, query_weight=0.4)
    assert fb_zero is True
    assert vec_zero == [1.0, 0.0]


def test_hyde_canceling_opposite_vectors_falls_back_to_query_anchor() -> None:
    query = "exact query"
    draft = "opposite draft"
    embedder = _DictEmbedder({query: [1.0, 0.0], draft: [-1.0, 0.0]})
    vec, used_fb = build_hyde_query_vector(query, [draft], embedder, query_weight=0.5)
    assert used_fb is True
    assert vec == [1.0, 0.0]


def test_hyde_zero_num_hypothetical_or_zero_top_k_skips_unnecessary_work() -> None:
    query = "ping health"
    embedder = _DictEmbedder({query: [1.0, 0.0]})
    generator = _StaticGenerator(["should not be called"])
    corpus = [IndexedDoc("d1", "health doc", (1.0, 0.0))]

    res_no_draft = hyde_search(
        query, corpus, generator, embedder, top_k=1, num_hypothetical_docs=0
    )
    assert generator.calls == []
    assert res_no_draft.used_fallback is True
    assert res_no_draft.hypothetical_docs == ()
    assert [h.doc_id for h in res_no_draft.hits] == ["d1"]

    res_zero_k = hyde_search(
        query, corpus, generator, embedder, top_k=0, num_hypothetical_docs=1
    )
    assert res_zero_k.hits == []


@pytest.mark.parametrize(
    ("query", "top_k", "num_docs", "weight"),
    [
        ("", 3, 1, 0.5),
        ("   ", 3, 1, 0.5),
        ("ok", -1, 1, 0.5),
        ("ok", True, 1, 0.5),
        ("ok", 3, -2, 0.5),
        ("ok", 3, 1, -0.1),
        ("ok", 3, 1, 1.2),
    ],
)
def test_hyde_invalid_arguments_raise_value_error(
    query: str, top_k: int, num_docs: int, weight: float
) -> None:
    embedder = _DictEmbedder({"ok": [1.0, 0.0], "d": [0.0, 1.0]})
    generator = _StaticGenerator(["d"])
    corpus = [IndexedDoc("doc_1", "text", (1.0, 0.0))]
    with pytest.raises(ValueError):
        hyde_search(
            query,
            corpus,
            generator,
            embedder,
            top_k=top_k,
            num_hypothetical_docs=num_docs,
            query_weight=weight,
        )


def test_dimension_mismatch_and_zero_query_norm_raise_value_error() -> None:
    with pytest.raises(ValueError):
        cosine_similarity([1.0, 0.0], [1.0, 0.0, 0.0])

    embedder = _DictEmbedder({"bad": [0.0, 0.0], "ok": [1.0, 0.0], "mismatch": [1.0, 0.0, 0.0]})
    with pytest.raises(ValueError):
        build_hyde_query_vector("bad", [], embedder)
    with pytest.raises(ValueError):
        build_hyde_query_vector("ok", ["mismatch"], embedder)
