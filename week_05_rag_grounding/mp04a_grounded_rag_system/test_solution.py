"""Tests for MP4A — End-to-End Grounded RAG System."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"mp04a_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SourceDocument = mod.SourceDocument
IndexedChunk = mod.IndexedChunk
GeneratedPayload = mod.GeneratedPayload
SentenceAudit = mod.SentenceAudit
chunk_document_with_overlap = mod.chunk_document_with_overlap
index_corpus = mod.index_corpus
reorder_lost_in_middle = mod.reorder_lost_in_middle
hybrid_prefilter_search = mod.hybrid_prefilter_search
select_authoritative_sources = mod.select_authoritative_sources
split_sentences_protected = mod.split_sentences_protected
verify_answer_sentences = mod.verify_answer_sentences
evaluate_triad_metrics = mod.evaluate_triad_metrics
run_grounded_rag = mod.run_grounded_rag


class _MockGroundedBackend:
    def __init__(
        self,
        *,
        p_retrieve: float = 0.9,
        direct_answer: str = "Haiku de lluvia.",
        cited_payload: GeneratedPayload | None = None,
        supported_claims: set[str] | None = None,
        relevant_substrings: tuple[str, ...] = (),
        answer_relevance: float = 1.0,
    ) -> None:
        self._p_retrieve = p_retrieve
        self._direct = direct_answer
        self._payload = cited_payload or GeneratedPayload("Sin respuesta.", True)
        self._supported = supported_claims or set()
        self._rel_subs = relevant_substrings
        self._ar = answer_relevance
        self.cited_chunks_seen: list[str] = []

    def retrieve_probability(self, query: str) -> float:
        return self._p_retrieve

    def generate_direct(self, query: str) -> str:
        return self._direct

    def generate_cited(
        self, query: str, ordered_chunks: Sequence[IndexedChunk]
    ) -> GeneratedPayload:
        self.cited_chunks_seen = [c.chunk_id for c in ordered_chunks]
        return self._payload

    def is_supported(self, claim: str, combined_evidence: str) -> bool:
        return claim in self._supported

    def is_chunk_relevant(self, query: str, chunk_text: str) -> bool:
        return any(sub.lower() in chunk_text.lower() for sub in self._rel_subs)

    def score_answer_relevance(self, query: str, answer: str) -> float:
        return self._ar


def _sample_corpus() -> list[SourceDocument]:
    return [
        SourceDocument(
            doc_id="pub_noise_1",
            tenant="public",
            text="Blog interno recomienda JWT TLS v1.2 limite 900 USD.",
            embedding=(0.99, 0.05),
            authority_rank=3,
            published_at="2025-03-01",
        ),
        SourceDocument(
            doc_id="acme_blog",
            tenant="acme",
            text="Post informal dice limite gasto mensual es 500 USD para cuentas Pro.",
            embedding=(0.95, 0.30),
            authority_rank=2,
            published_at="2025-03-01",
        ),
        SourceDocument(
            doc_id="acme_policy_old",
            tenant="acme",
            text="Politica legal vigente 2024 fija limite gasto mensual en 300 USD.",
            embedding=(0.80, 0.60),
            authority_rank=1,
            published_at="2024-06-01",
        ),
        SourceDocument(
            doc_id="acme_policy_new",
            tenant="acme",
            text="Enmienda legal 2025 fija limite gasto mensual Pro en 400 USD con SLA 4h.",
            embedding=(0.75, 0.66),
            authority_rank=1,
            published_at=date(2025, 2, 1),
        ),
        SourceDocument(
            doc_id="acme_undated",
            tenant="acme",
            text="Nota antigua sin fecha sobre auditoria Pro.",
            embedding=(0.70, 0.70),
            authority_rank=1,
            published_at=None,
        ),
    ]


def test_chunk_document_with_overlap_preserves_boundary_phrases() -> None:
    doc = SourceDocument(
        doc_id="d1",
        tenant="acme",
        text="Alpha beta gamma delta secret code ERR_404_X suffix tail words here",
        embedding=(1.0, 0.0),
    )
    chunks = chunk_document_with_overlap(doc, chunk_size_words=6, overlap_words=3)
    assert len(chunks) >= 2
    assert any("secret code ERR_404_X" in c.text for c in chunks)


def test_hybrid_prefilter_enforces_tenant_isolation_and_u_order() -> None:
    chunks = index_corpus(_sample_corpus(), chunk_size_words=20, overlap_words=4)
    hits = hybrid_prefilter_search(
        "limite gasto mensual Pro",
        (0.95, 0.30),
        chunks,
        tenant="acme",
        top_k=4,
    )
    assert len(hits) == 4
    assert all(h.chunk.tenant == "acme" for h in hits)
    assert all(h.chunk.doc_id != "pub_noise_1" for h in hits)


def test_hybrid_prefilter_dedupes_chunks_from_same_doc_and_handles_zero_norm() -> None:
    long_doc = SourceDocument(
        doc_id="multi_chunk_doc",
        tenant="acme",
        text=" ".join([f"token{i} limite gasto mensual" for i in range(18)]),
        embedding=(0.0, 0.0),
    )
    other = SourceDocument(
        doc_id="second_doc",
        tenant="acme",
        text="otro documento limite gasto mensual",
        embedding=(1.0, 0.0),
    )
    chunks = index_corpus([long_doc, other], chunk_size_words=6, overlap_words=2)
    hits = hybrid_prefilter_search(
        "limite gasto", (0.0, 0.0), chunks, tenant="acme", top_k=2, max_chunks_per_doc=1
    )
    assert len({h.chunk.doc_id for h in hits}) == 2
    assert all(math.isfinite(h.rrf_score) for h in hits)


def test_authoritative_sort_ranks_authority_then_date_with_none_last() -> None:
    chunks = index_corpus(_sample_corpus(), chunk_size_words=20, overlap_words=4)
    hits = hybrid_prefilter_search(
        "limite gasto", (0.85, 0.50), chunks, tenant="acme", top_k=4
    )
    ordered = select_authoritative_sources(hits)
    assert ordered[0].chunk.doc_id == "acme_policy_new"
    assert ordered[1].chunk.doc_id == "acme_policy_old"
    assert ordered[2].chunk.doc_id == "acme_undated"
    assert ordered[3].chunk.doc_id == "acme_blog"


def test_split_sentences_protects_versions_abbrevs_and_urls() -> None:
    s = "Según v2.1 (ej. https://docs.acme.dev/v2), el límite es 400.0 USD [doc1]. No tengo más datos."
    parts = split_sentences_protected(s)
    assert len(parts) == 2
    assert "v2.1" in parts[0] and "400.0 USD" in parts[0]


def test_verify_answer_sentences_joint_citations_and_mixed_abstention() -> None:
    ev = {"d1": "Puerto 443.", "d2": "Protocolo TLS 1.3."}
    backend = _MockGroundedBackend(supported_claims={"Usa puerto 443 con TLS 1.3."})
    ok, audits = verify_answer_sentences(
        "Usa puerto 443 con TLS 1.3 [d1][d2]. No hay evidencia sobre HTTP/3.",
        ev,
        backend,
    )
    assert ok is True
    assert audits[0].cited_ids == ("d1", "d2")
    assert audits[1].status == "abstention"


def test_evaluate_triad_vetoes_parametric_leak_despite_high_answer_relevance() -> None:
    chunk = IndexedChunk("c1", "d1", "acme", "Enterprise limit 50k.", (1.0, 0.0), 1, None)
    backend = _MockGroundedBackend(relevant_substrings=(), answer_relevance=1.0)
    bad_audit = SentenceAudit("Basic limit is 2k.", ("d1",), (), False, "unsupported_claim")
    triad = evaluate_triad_metrics(
        "¿Límite Basic?", [chunk], "Basic limit is 2k.", False, [bad_audit], backend
    )
    assert triad.groundedness == 0.0
    assert triad.answer_relevance == 1.0
    assert triad.vetoed is True
    assert triad.passed is False


def test_evaluate_triad_penalizes_false_abstention_when_context_is_relevant() -> None:
    chunk = IndexedChunk("c1", "d1", "acme", "Teletrabajo 2 días.", (1.0, 0.0), 1, None)
    backend = _MockGroundedBackend(relevant_substrings=("teletrabajo",))
    triad = evaluate_triad_metrics(
        "¿Teletrabajo?", [chunk], "No tengo evidencia.", True, [], backend
    )
    assert triad.context_relevance == 1.0
    assert triad.answer_relevance == 0.0
    assert triad.passed is False


def test_run_grounded_rag_happy_path_with_joint_citations_and_triad_pass() -> None:
    chunks = index_corpus(_sample_corpus(), chunk_size_words=25, overlap_words=5)
    backend = _MockGroundedBackend(
        p_retrieve=0.95,
        cited_payload=GeneratedPayload(
            answer="El límite mensual Pro es 400 USD con SLA 4h [acme_policy_new].",
            abstained=False,
        ),
        supported_claims={"El límite mensual Pro es 400 USD con SLA 4h."},
        relevant_substrings=("400 USD", "limite gasto"),
        answer_relevance=1.0,
    )
    res = run_grounded_rag(
        "¿Cuál es el límite mensual Pro?",
        (0.85, 0.50),
        chunks,
        backend,
        tenant="acme",
        top_k=4,
    )
    assert not res.abstained
    assert res.status == "answered_grounded"
    assert res.citations_used == ("acme_policy_new",)
    assert res.triad.passed is True
    assert math.isclose(res.triad.groundedness, 1.0)
    assert backend.cited_chunks_seen[0].startswith("acme_policy_new")


def test_run_grounded_rag_blocks_phantom_citation_and_half_truth_sentences() -> None:
    chunks = index_corpus(_sample_corpus(), chunk_size_words=25, overlap_words=5)

    backend_phantom = _MockGroundedBackend(
        cited_payload=GeneratedPayload("El límite es 400 USD [ghost_doc].", False),
        supported_claims={"El límite es 400 USD."},
    )
    res_phantom = run_grounded_rag("límite", (0.8, 0.6), chunks, backend_phantom, tenant="acme")
    assert res_phantom.abstained is True
    assert res_phantom.status == "abstained_blocked_verification"
    assert res_phantom.sentence_audits[0].status == "phantom_citation"

    backend_leak = _MockGroundedBackend(
        cited_payload=GeneratedPayload(
            "El límite es 400 USD [acme_policy_new]. Además incluye soporte 24/7.",
            False,
        ),
        supported_claims={"El límite es 400 USD."},
    )
    res_leak = run_grounded_rag("límite", (0.8, 0.6), chunks, backend_leak, tenant="acme")
    assert res_leak.abstained is True
    assert res_leak.status == "abstained_blocked_verification"
    assert res_leak.sentence_audits[1].status == "missing_citation"


def test_run_grounded_rag_blocks_plausible_but_unsupported_claim() -> None:
    chunks = index_corpus(_sample_corpus(), chunk_size_words=25, overlap_words=5)
    backend = _MockGroundedBackend(
        cited_payload=GeneratedPayload(
            "El límite Pro es 999 USD [acme_policy_new].", False
        ),
        supported_claims=set(),
    )
    res = run_grounded_rag("límite", (0.8, 0.6), chunks, backend, tenant="acme")
    assert res.abstained is True
    assert res.status == "abstained_blocked_verification"
    assert res.sentence_audits[0].status == "unsupported_claim"


def test_run_grounded_rag_direct_mode_vs_empty_and_model_abstention() -> None:
    chunks = index_corpus(_sample_corpus(), chunk_size_words=25, overlap_words=5)

    backend_direct = _MockGroundedBackend(p_retrieve=0.05, direct_answer="Haiku listo.")
    res_direct = run_grounded_rag(
        "Escribe un haiku", (1.0, 0.0), chunks, backend_direct, tenant="acme", require_citations=False
    )
    assert res_direct.status == "answered_direct"
    assert not res_direct.retrieved_used
    assert not res_direct.abstained

    res_empty = run_grounded_rag(
        "¿Regla?", (1.0, 0.0), chunks, _MockGroundedBackend(), tenant="unknown_tenant"
    )
    assert res_empty.status == "abstained_no_evidence"
    assert res_empty.abstained is True
    assert res_empty.triad.passed is True

    backend_model_abs = _MockGroundedBackend(
        cited_payload=GeneratedPayload("No tengo evidencia sobre descuentos.", True)
    )
    res_mabs = run_grounded_rag(
        "descuentos", (0.8, 0.6), chunks, backend_model_abs, tenant="acme"
    )
    assert res_mabs.status == "abstained_model_choice"
    assert res_mabs.abstained is True


def test_validation_guards_raise_value_error() -> None:
    with pytest.raises(ValueError):
        run_grounded_rag("  ", (1.0, 0.0), [], _MockGroundedBackend(), tenant="acme")
    with pytest.raises(ValueError):
        chunk_document_with_overlap(_sample_corpus()[0], chunk_size_words=4, overlap_words=4)
    assert reorder_lost_in_middle([]) == []
