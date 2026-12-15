"""MP4A: End-to-End Grounded RAG System with Citations, Abstention, and Triad Eval."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Literal, Protocol

PipelineStatus = Literal[
    "answered_grounded",
    "answered_direct",
    "abstained_no_evidence",
    "abstained_model_choice",
    "abstained_blocked_verification",
]


@dataclass(frozen=True, slots=True)
class SourceDocument:
    """Authoritative source document belonging to a tenant."""

    doc_id: str
    tenant: str
    text: str
    embedding: tuple[float, ...]
    authority_rank: int = 1
    published_at: date | str | None = None
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class IndexedChunk:
    """Chunk derived from a SourceDocument."""

    chunk_id: str
    doc_id: str
    tenant: str
    text: str
    embedding: tuple[float, ...]
    authority_rank: int
    published_at: date | None


@dataclass(frozen=True, slots=True)
class RetrievalHit:
    """Ranked retrieved chunk with RRF score."""

    chunk: IndexedChunk
    rrf_score: float


@dataclass(frozen=True, slots=True)
class GeneratedPayload:
    """Output produced by the generator backend."""

    answer: str
    abstained: bool
    reason: str = ""


class GroundedBackendProtocol(Protocol):
    """Protocol abstracting gate scoring, direct/cited generation, and NLI verification."""

    def retrieve_probability(self, query: str) -> float:
        """Return p(Retrieve=yes | query) in [0.0, 1.0]."""
        ...

    def generate_direct(self, query: str) -> str:
        """Generate direct response when retrieval is unnecessary."""
        ...

    def generate_cited(self, query: str, ordered_chunks: Sequence[IndexedChunk]) -> GeneratedPayload:
        """Generate grounded answer citing [doc_id] or explicit abstention."""
        ...

    def is_supported(self, claim: str, combined_evidence: str) -> bool:
        """Return True iff ``combined_evidence`` entails ``claim``."""
        ...

    def is_chunk_relevant(self, query: str, chunk_text: str) -> bool:
        """Return True iff ``chunk_text`` is relevant to ``query``."""
        ...

    def score_answer_relevance(self, query: str, answer: str) -> float:
        """Return relevance in [0.0, 1.0] for how well ``answer`` answers ``query``."""
        ...


@dataclass(frozen=True, slots=True)
class SentenceAudit:
    """Verification outcome for one sentence."""

    sentence: str
    cited_ids: tuple[str, ...]
    phantom_ids: tuple[str, ...]
    supported: bool
    status: str


@dataclass(frozen=True, slots=True)
class TriadReport:
    """Reference-free RAG Triad quality report."""

    context_relevance: float
    groundedness: float
    answer_relevance: float
    overall_score: float
    vetoed: bool
    passed: bool


@dataclass(frozen=True, slots=True)
class GroundedRAGOutput:
    """Complete result and audit trail of the grounded RAG pipeline."""

    query: str
    status: PipelineStatus
    answer: str
    abstained: bool
    retrieved_used: bool
    citations_used: tuple[str, ...]
    ordered_chunk_ids: tuple[str, ...]
    sentence_audits: tuple[SentenceAudit, ...]
    triad: TriadReport


def chunk_document_with_overlap(
    doc: SourceDocument,
    *,
    chunk_size_words: int = 12,
    overlap_words: int = 3,
) -> list[IndexedChunk]:
    """Split a SourceDocument into overlapping IndexedChunk entries."""
    raise NotImplementedError("Stage 1: Implement overlapping document chunking.")


def index_corpus(
    docs: Sequence[SourceDocument],
    *,
    chunk_size_words: int = 12,
    overlap_words: int = 3,
) -> list[IndexedChunk]:
    """Chunk an entire SourceDocument collection cleanly."""
    raise NotImplementedError("Stage 1: Implement corpus indexing.")


def reorder_lost_in_middle(hits: Sequence[RetrievalHit]) -> list[RetrievalHit]:
    """Place strongest chunks at start and end edges of context window."""
    raise NotImplementedError("Stage 2: Implement Lost-in-the-Middle edge placement.")


def hybrid_prefilter_search(
    query: str,
    query_embedding: Sequence[float],
    chunks: Sequence[IndexedChunk],
    *,
    tenant: str,
    top_k: int = 4,
    rrf_k: int = 60,
    max_chunks_per_doc: int = 1,
) -> list[RetrievalHit]:
    """Pre-filter by tenant, run Dense + BM25 RRF fusion, dedupe per doc, and U-order."""
    raise NotImplementedError("Stage 2: Implement tenant-prefiltered hybrid search.")


def select_authoritative_sources(hits: Sequence[RetrievalHit]) -> list[RetrievalHit]:
    """Sort hits prioritizing authority_rank (asc) then published_at recency (None last)."""
    raise NotImplementedError("Stage 3: Implement authoritative source prioritization.")


def split_sentences_protected(text: str) -> list[str]:
    """Split text into sentences while protecting versions (v1.2), decimals, URLs, and abbrevs."""
    raise NotImplementedError("Stage 4: Implement protected sentence splitter.")


def verify_answer_sentences(
    answer: str,
    evidence_by_doc: Mapping[str, str],
    backend: GroundedBackendProtocol,
) -> tuple[bool, tuple[SentenceAudit, ...]]:
    """Verify every factual sentence cites valid docs and is entailed by their joint text."""
    raise NotImplementedError("Stage 4: Implement per-sentence citation verification.")


def evaluate_triad_metrics(
    query: str,
    chunks: Sequence[IndexedChunk],
    answer: str,
    abstained: bool,
    sentence_audits: Sequence[SentenceAudit],
    backend: GroundedBackendProtocol,
    *,
    groundedness_veto_threshold: float = 0.8,
    min_overall_score: float = 0.65,
) -> TriadReport:
    """Compute Context Relevance, Groundedness, Answer Relevance, and vetoed aggregation."""
    raise NotImplementedError("Stage 4: Implement RAG Triad evaluation.")


def run_grounded_rag(
    query: str,
    query_embedding: Sequence[float],
    chunks: Sequence[IndexedChunk],
    backend: GroundedBackendProtocol,
    *,
    tenant: str,
    top_k: int = 4,
    delta: float = 0.2,
    require_citations: bool = True,
    prioritize_authority: bool = True,
    abstention_message: str = "No hay evidencia verificable suficiente para responder.",
) -> GroundedRAGOutput:
    """Execute end-to-end gated, pre-filtered, verified, and triad-evaluated RAG pipeline."""
    raise NotImplementedError("Stage 4: Implement full Grounded RAG orchestrator.")
