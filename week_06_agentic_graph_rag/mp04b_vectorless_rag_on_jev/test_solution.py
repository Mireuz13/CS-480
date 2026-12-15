"""Tests for MP4B — Vectorless Structural RAG System on Jev."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"mp04b_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
JevDocument = mod.JevDocument
VectorlessDraft = mod.VectorlessDraft
VectorlessIndex = mod.VectorlessIndex
tokenize_technical = mod.tokenize_technical
parse_hierarchical_sections = mod.parse_hierarchical_sections
assemble_budgeted_context = mod.assemble_budgeted_context
run_vectorless_rag = mod.run_vectorless_rag


class _MockJevModel:
    def __init__(self, followup: str | None, draft: VectorlessDraft) -> None:
        self._followup = followup
        self._draft = draft
        self.sections_passed: list[str] = []

    def suggest_followup(
        self, query: str, initial_hits: Sequence[mod.StructuralHit]
    ) -> str | None:
        return self._followup

    def synthesize(
        self, query: str, context_sections: Sequence[mod.HierarchicalSection]
    ) -> VectorlessDraft:
        self.sections_passed = [s.section_id for s in context_sections]
        return self._draft


def _sample_docs() -> list[JevDocument]:
    runbook = """# Jev Storage Engine
Intro overview of Jev storage.

## Lease Timeout Configuration
Default `jev_lease_ttl_ms` is 15000 ms for active shards.
For rotation see TLS Key Rotation.
```bash
# This bash comment inside fenced code MUST NOT become a heading!
export JEV_TIMEOUT=15000
```

### Error ERR_JEV_409
Shard conflict triggers backoff retry. See Lease Timeout Configuration.

## TLS Key Rotation
Rotate certificates every 30 days using `jev-ctl rotate-tls`.
"""
    bloated_appendix = """# Appendix Notes
""" + ("timeout configuration filler note unrelated to exact title\n" * 40)

    other_tenant_doc = """# Acme Secret Runbook
## Lease Timeout Configuration
Acme lease ttl is 999 ms (`jev_lease_ttl_ms`).
"""
    return [
        JevDocument("jev_core", runbook, tenant="public", category="storage"),
        JevDocument("jev_appendix", bloated_appendix, tenant="public", category="storage"),
        JevDocument("acme_secret", other_tenant_doc, tenant="acme", category="security"),
    ]


def _build_index() -> VectorlessIndex:
    sections: list[mod.HierarchicalSection] = []
    for d in _sample_docs():
        sections.extend(parse_hierarchical_sections(d))
    return VectorlessIndex(sections)


def test_parse_ignores_hash_comments_inside_fenced_code_blocks() -> None:
    sections = parse_hierarchical_sections(_sample_docs()[0])
    titles = [s.title for s in sections]
    assert "# This bash comment inside fenced code MUST NOT become a heading!" not in " ".join(titles)
    assert "Jev Storage Engine" in titles
    assert "Lease Timeout Configuration" in titles
    assert "Error ERR_JEV_409" in titles
    err_sec = next(s for s in sections if s.title == "Error ERR_JEV_409")
    assert err_sec.section_path == (
        "Jev Storage Engine",
        "Lease Timeout Configuration",
        "Error ERR_JEV_409",
    )
    assert err_sec.parent_section_id is not None


def test_tokenize_technical_preserves_snake_and_code_identifiers() -> None:
    toks = tokenize_technical("Check jev_lease_ttl_ms and ERR_JEV_409 now.")
    assert "jev_lease_ttl_ms" in toks
    assert "err_jev_409" in toks
    assert "409" in toks


def test_heading_boost_and_bm25_b_normalization_beat_bloated_appendix() -> None:
    idx = _build_index()
    hits = idx.search("Lease Timeout Configuration", tenant="public", top_k=3)
    assert hits[0].section.title == "Lease Timeout Configuration"
    assert hits[0].section.doc_id == "jev_core"
    assert hits[0].heading_boost > 0.0


def test_prefilter_enforces_strict_tenant_and_category_isolation() -> None:
    idx = _build_index()
    pub_hits = idx.search("jev_lease_ttl_ms", tenant="public", top_k=5)
    assert all(h.section.tenant == "public" for h in pub_hits)
    assert all(h.section.doc_id != "acme_secret" for h in pub_hits)

    acme_hits = idx.search("jev_lease_ttl_ms", tenant="acme", top_k=5)
    assert [h.section.doc_id for h in acme_hits] == ["acme_secret"]

    cat_empty = idx.search("Lease Timeout", tenant="public", category="billing", top_k=3)
    assert cat_empty == []


def test_assemble_budgeted_context_dedupes_and_enforces_max_tokens() -> None:
    idx = _build_index()
    hits = idx.search("Jev Storage Engine Lease Timeout", tenant="public", top_k=4)
    dup_hits = [hits[0], hits[0]] + hits[1:]
    ctx = assemble_budgeted_context(dup_hits, max_tokens=90)
    assert len({s.section_id for s in ctx}) == len(ctx)
    assert sum(s.token_count for s in ctx) <= 90


def test_run_vectorless_rag_single_hop_grounded() -> None:
    idx = _build_index()
    hits = idx.search("jev_lease_ttl_ms", tenant="public", top_k=1)
    sid = hits[0].section.section_id
    model = _MockJevModel(
        followup=None,
        draft=VectorlessDraft(f"jev_lease_ttl_ms is 15000 ms [{sid}].", (sid,)),
    )
    res = run_vectorless_rag("jev_lease_ttl_ms?", idx, model, tenant="public")
    assert not res.abstained
    assert res.hops_executed == 1
    assert res.cited_section_ids == (sid,)


def test_run_vectorless_rag_two_hop_cross_reference_lookup() -> None:
    idx = _build_index()
    lease_sec = idx.search("Lease Timeout Configuration", tenant="public", top_k=1)[0].section
    tls_sec = idx.search("TLS Key Rotation", tenant="public", top_k=1)[0].section
    model = _MockJevModel(
        followup="TLS Key Rotation",
        draft=VectorlessDraft(
            f"TTL is 15s [{lease_sec.section_id}] and TLS rotates via jev-ctl [{tls_sec.section_id}].",
            (lease_sec.section_id, tls_sec.section_id),
        ),
    )
    res = run_vectorless_rag("Lease Timeout Configuration", idx, model, tenant="public", top_k=1)
    assert not res.abstained
    assert res.hops_executed == 2
    assert set(res.cited_section_ids) == {lease_sec.section_id, tls_sec.section_id}


def test_blocks_phantom_citations_and_ignores_duplicate_followup() -> None:
    idx = _build_index()
    # Duplicate followup matching original query must NOT execute hop 2
    model_dup = _MockJevModel(
        followup="  lease  timeout configuration ",
        draft=VectorlessDraft("Bad [ghost_section]", ("ghost_section",)),
    )
    res = run_vectorless_rag("Lease Timeout Configuration", idx, model_dup, tenant="public")
    assert res.hops_executed == 1
    assert res.abstained is True
    assert res.cited_section_ids == ()


def test_empty_tenant_results_abstains_cleanly() -> None:
    idx = _build_index()
    model = _MockJevModel(None, VectorlessDraft("unused", ()))
    res = run_vectorless_rag("jev_lease_ttl_ms", idx, model, tenant="missing_tenant")
    assert res.abstained is True
    assert res.selected_section_ids == ()


def test_invalid_inputs_raise_value_error() -> None:
    idx = _build_index()
    model = _MockJevModel(None, VectorlessDraft("x", ()))
    with pytest.raises(ValueError):
        parse_hierarchical_sections(JevDocument("", "# Hi"))
    with pytest.raises(ValueError):
        idx.search("  ", tenant="public")
    with pytest.raises(ValueError):
        idx.search("ok", tenant="public", heading_weight=-1.0)
    with pytest.raises(ValueError):
        assemble_budgeted_context([], max_tokens=0)
    with pytest.raises(ValueError):
        run_vectorless_rag("ok", idx, model, tenant="public", top_k=0)
    with pytest.raises(ValueError):
        run_vectorless_rag("  ", idx, model, tenant="public")


def test_parse_handles_preamble_intro_and_sibling_heading_pop() -> None:
    doc = JevDocument(
        "d_sib",
        "Preamble before headings.\n\n# Root\nR body\n## Child A\nA body\n## Child B\nB body\n",
    )
    secs = parse_hierarchical_sections(doc)
    by_title = {s.title: s for s in secs}
    assert by_title["d_sib"].level == 0
    assert by_title["Child B"].parent_section_id == by_title["Root"].section_id
    assert by_title["Child B"].section_path == ("Root", "Child B")


def test_model_explicit_abstention_passes_through_and_empty_search() -> None:
    idx = _build_index()
    assert idx.search("jev", tenant="public", top_k=0) == []
    assert VectorlessIndex([]).search("jev", tenant="public") == []
    model = _MockJevModel(None, VectorlessDraft("No hay info de SLA exacto.", (), abstained=True))
    res = run_vectorless_rag("Lease Timeout Configuration", idx, model, tenant="public")
    assert res.abstained is True
    assert "No hay info" in res.answer


def test_assemble_budgeted_context_handles_oversized_single_section() -> None:
    idx = _build_index()
    hits = idx.search("Appendix Notes", tenant="public", top_k=2)
    assert assemble_budgeted_context(hits, max_tokens=2) == []
