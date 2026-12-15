"""Suite determinista pytest para #76: Filter by Metadata Before You Rank."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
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
MetadataRecord = mod.MetadataRecord
MetadataFilter = mod.MetadataFilter
matches_filter = mod.matches_filter
prefilter_and_rank = mod.prefilter_and_rank
naive_postfilter_and_rank = mod.naive_postfilter_and_rank


def _make_records() -> list[MetadataRecord]:
    return [
        # Two beta-tenant docs with higher cosine similarity to [1, 0]
        MetadataRecord(
            doc_id="beta_1",
            tenant_id="beta",
            year=2025,
            tags=("billing", "sla"),
            access_level="internal",
            vector=np.array([1.0, 0.0]),
        ),
        MetadataRecord(
            doc_id="beta_2",
            tenant_id="beta",
            year=2025,
            tags=("billing",),
            access_level="public",
            vector=np.array([0.99, 0.1]),
        ),
        # Valid acme docs slightly lower cosine similarity
        MetadataRecord(
            doc_id="acme_old",
            tenant_id="acme",
            year=2021,
            tags=("billing", "sla"),
            access_level="public",
            vector=np.array([0.95, 0.2]),
        ),
        MetadataRecord(
            doc_id="acme_new_1",
            tenant_id="acme",
            year=2024,
            tags=("billing", "sla"),
            access_level="public",
            vector=np.array([0.85, 0.4]),
        ),
        MetadataRecord(
            doc_id="acme_new_2",
            tenant_id="acme",
            year=2025,
            tags=("sla", "billing", "eu"),
            access_level="internal",
            vector=np.array([0.75, 0.5]),
        ),
        MetadataRecord(
            doc_id="acme_restricted",
            tenant_id="acme",
            year=2025,
            tags=("billing", "sla"),
            access_level="secret",
            vector=np.array([0.98, 0.05]),
        ),
    ]


def test_prefilter_prevents_empty_results_that_postfilter_suffers() -> None:
    records = _make_records()
    flt = MetadataFilter(
        tenant_id="acme",
        min_year=2024,
        required_tags=("billing", "sla"),
        allowed_access_levels=frozenset({"public", "internal"}),
    )
    query_vec = [1.0, 0.0]

    post_hits = naive_postfilter_and_rank(query_vec, records, flt, top_k=2)
    pre_hits = prefilter_and_rank(query_vec, records, flt, top_k=2)

    assert post_hits == []
    assert [doc_id for doc_id, _ in pre_hits] == ["acme_new_1", "acme_new_2"]


def test_matches_filter_enforces_all_metadata_predicates() -> None:
    records = _make_records()
    flt = MetadataFilter(
        tenant_id="acme",
        min_year=2024,
        max_year=2025,
        required_tags=("Billing", "SLA"),
        allowed_access_levels=frozenset({"public", "internal"}),
    )
    matched = [r.doc_id for r in records if matches_filter(r, flt)]
    assert matched == ["acme_new_1", "acme_new_2"]


def test_empty_match_and_zero_top_k_return_empty() -> None:
    records = _make_records()
    no_match = MetadataFilter(tenant_id="non_existent")
    assert prefilter_and_rank([1.0, 0.0], records, no_match, top_k=3) == []
    assert prefilter_and_rank([1.0, 0.0], records, MetadataFilter(), top_k=0) == []


def test_zero_norm_vector_and_tie_break() -> None:
    records = [
        MetadataRecord("d_b", "t1", 2025, (), "public", np.array([0.0, 0.0])),
        MetadataRecord("d_a", "t1", 2025, (), "public", np.array([0.0, 0.0])),
    ]
    hits = prefilter_and_rank([1.0, 0.0], records, MetadataFilter(tenant_id="t1"), top_k=2)
    assert hits == [("d_a", 0.0), ("d_b", 0.0)]


def test_unbounded_filter_returns_global_top_k() -> None:
    records = _make_records()
    hits = prefilter_and_rank([1.0, 0.0], records, MetadataFilter(), top_k=3)
    assert [doc_id for doc_id, _ in hits] == ["beta_1", "acme_restricted", "beta_2"]


def test_tenant_isolation_holds_even_with_identical_vectors() -> None:
    records = [
        MetadataRecord("beta_secret", "beta", 2025, ("sla",), "public", np.array([1.0, 0.0])),
        MetadataRecord("acme_only", "acme", 2025, ("sla",), "public", np.array([1.0, 0.0])),
    ]
    hits = prefilter_and_rank([1.0, 0.0], records, MetadataFilter(tenant_id="acme"), top_k=5)
    assert [doc_id for doc_id, _ in hits] == ["acme_only"]


def test_invalid_inputs_raise_value_error() -> None:
    records = _make_records()
    with pytest.raises(ValueError):
        MetadataFilter(min_year=2026, max_year=2024)
    with pytest.raises(ValueError):
        prefilter_and_rank([1.0, 0.0], records, MetadataFilter(), top_k=-1)
    with pytest.raises(ValueError):
        prefilter_and_rank([1.0, 0.0, 0.0], records, MetadataFilter(), top_k=2)
    with pytest.raises(ValueError):
        prefilter_and_rank([float("nan"), 0.0], records, MetadataFilter(), top_k=2)


@pytest.mark.live
def test_live_metadata_prefilter_vector_db() -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("Set OPENAI_API_KEY to run live pre-filtering test.")
    pytest.skip("Live pre-filtering test requires external vector store.")
