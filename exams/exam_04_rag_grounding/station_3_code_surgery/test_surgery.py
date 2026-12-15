"""Tests for Exam 04 Station 3 — Grounded RAG Surgery."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from datetime import date
from pathlib import Path
from types import ModuleType

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"exam_04_s3_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
PolicyChunk = mod.PolicyChunk
build_hyde_vector = mod.build_hyde_vector
retrieve_for_tenant = mod.retrieve_for_tenant
verify_citations_per_sentence = mod.verify_citations_per_sentence
pick_authoritative_claim = mod.pick_authoritative_claim


def test_hyde_vector_normalizes_and_handles_empty_or_zero_drafts() -> None:
    vec = build_hyde_vector([1.0, 0.0], [[0.0, 1.0]], query_weight=0.5)
    norm = math.sqrt(sum(v * v for v in vec))
    assert math.isclose(norm, 1.0, rel_tol=1e-6)
    assert math.isclose(vec[0], 1.0 / math.sqrt(2.0), rel_tol=1e-6)

    fb = build_hyde_vector([3.0, 0.0], [[0.0, 0.0]], query_weight=0.4)
    assert fb == [1.0, 0.0]

    fb_empty = build_hyde_vector([3.0, 0.0], [], query_weight=0.4)
    assert fb_empty == [1.0, 0.0]


def test_retrieve_for_tenant_prefilters_and_never_leaks_hypothetical_drafts() -> None:
    corpus = [
        PolicyChunk("pub_1", "public", "Public doc", (0.99, 0.05)),
        PolicyChunk("pub_2", "public", "Public doc 2", (0.98, 0.06)),
        PolicyChunk("pub_3", "public", "Public doc 3", (0.97, 0.07)),
        PolicyChunk("acme_1", "acme", "Real acme doc 1", (0.80, 0.60)),
        PolicyChunk("acme_2", "acme", "Real acme doc 2", (0.75, 0.66)),
    ]
    hits = retrieve_for_tenant(
        (1.0, 0.0),
        corpus,
        tenant="acme",
        hypothetical_drafts=[("Synthetic draft", (0.99, 0.01))],
        top_k=2,
    )
    assert [h.doc_id for h in hits] == ["acme_1", "acme_2"]
    assert all(not h.doc_id.startswith("hypothetical_") for h in hits)


def test_verify_citations_rejects_uncited_second_sentence_and_phantom_grouped_ids() -> None:
    docs = {"doc_1": "API v2.1 cuesta 29.5 USD.", "doc_2": "Soporte responde en 4h."}

    # S1 contains version v2.1 & decimal 29.5 + valid multi-cite; must PASS
    ok, errs = verify_citations_per_sentence(
        "La API v2.1 cuesta 29.5 USD y responde en 4h [doc_1, doc_2].", docs
    )
    assert ok is True
    assert errs == []

    # S2 is uncited leak even though S1 cites [doc_1] -> must FAIL
    ok_leak, errs_leak = verify_citations_per_sentence(
        "La API v2.1 cuesta 29.5 USD [doc_1]. El soporte es gratis 24/7.", docs
    )
    assert ok_leak is False
    assert any("missing_citation" in e for e in errs_leak)

    # Grouped phantom citation [doc_1, ghost_9] -> must FAIL
    ok_ghost, errs_ghost = verify_citations_per_sentence(
        "Dato mixto [doc_1, ghost_9].", docs
    )
    assert ok_ghost is False
    assert any("ghost_9" in e for e in errs_ghost)


def test_pick_authoritative_claim_handles_none_date_and_exposes_ties() -> None:
    chunks_with_none = [
        PolicyChunk("d_none", "acme", "SLA 99h", (1.0, 0.0), authority_rank=1, published_at=None),
        PolicyChunk(
            "d_dated",
            "acme",
            "SLA 4h",
            (0.8, 0.6),
            authority_rank=1,
            published_at=date(2025, 1, 15),
        ),
        PolicyChunk(
            "d_blog",
            "acme",
            "SLA 24h",
            (0.9, 0.1),
            authority_rank=2,
            published_at=date(2025, 3, 1),
        ),
    ]
    status, winners = pick_authoritative_claim(
        chunks_with_none, {"d_none": 0.99, "d_dated": 0.70, "d_blog": 0.95}
    )
    assert status == "resolved"
    assert [w.doc_id for w in winners] == ["d_dated"]

    tied = [
        PolicyChunk("d1", "acme", "14 dias", (1.0, 0.0), authority_rank=1, published_at=date(2025, 2, 1)),
        PolicyChunk("d2", "acme", "30 dias", (0.5, 0.5), authority_rank=1, published_at=date(2025, 2, 1)),
    ]
    tie_status, tie_winners = pick_authoritative_claim(tied, {"d1": 0.98, "d2": 0.40})
    assert tie_status == "tie_conflict"
    assert {w.doc_id for w in tie_winners} == {"d1", "d2"}
