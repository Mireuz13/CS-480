"""MP4A: End-to-End Grounded RAG System reference solution."""

from __future__ import annotations

import math
import re
from collections import Counter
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

_WORD_RE = re.compile(r"[a-z0-9_]+")
_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_DOC_ID_RE = re.compile(r"[A-Za-z0-9_.:-]+")
_URL_RE = re.compile(r"https?://\S+")
_VERSION_DEC_RE = re.compile(r"(?:[Vv]?\d+(?:\.\d+)+)")
_ABBREV_RE = re.compile(r"\b(?:ej\.|dr\.|dra\.|sr\.|sra\.|etc\.|vs\.|u\.s\.|ee\.uu\.)", re.I)
_ABSTENTION_PREFIXES = (
    "no hay evidencia",
    "no tengo evidencia",
    "no cuento con evidencia",
    "insufficient evidence",
    "cannot verify",
)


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


def _parse_date(raw: date | str | None) -> date | None:
    if raw is None:
        return None
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        s = raw.strip()
        return date.fromisoformat(s) if s else None
    raise ValueError(f"Unsupported date value: {raw!r}")


def _validate_positive_int(val: int, name: str) -> None:
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        raise ValueError(f"{name} must be positive int, got {val!r}")


def chunk_document_with_overlap(
    doc: SourceDocument,
    *,
    chunk_size_words: int = 12,
    overlap_words: int = 3,
) -> list[IndexedChunk]:
    """Split a SourceDocument into overlapping IndexedChunk entries."""
    _validate_positive_int(chunk_size_words, "chunk_size_words")
    if isinstance(overlap_words, bool) or overlap_words < 0 or overlap_words >= chunk_size_words:
        raise ValueError("overlap_words must satisfy 0 <= overlap_words < chunk_size_words")
    if isinstance(doc.authority_rank, bool) or doc.authority_rank <= 0:
        raise ValueError("authority_rank must be positive int")
    if not doc.embedding:
        raise ValueError("doc.embedding must not be empty")

    words = doc.text.split()
    if not words:
        return []
    parsed_date = _parse_date(doc.published_at)

    if len(words) <= chunk_size_words:
        return [
            IndexedChunk(
                chunk_id=f"{doc.doc_id}::c0",
                doc_id=doc.doc_id,
                tenant=doc.tenant,
                text=" ".join(words),
                embedding=doc.embedding,
                authority_rank=doc.authority_rank,
                published_at=parsed_date,
            )
        ]

    step = chunk_size_words - overlap_words
    chunks: list[IndexedChunk] = []
    start = 0
    idx = 0
    while start < len(words):
        end = start + chunk_size_words
        chunks.append(
            IndexedChunk(
                chunk_id=f"{doc.doc_id}::c{idx}",
                doc_id=doc.doc_id,
                tenant=doc.tenant,
                text=" ".join(words[start:end]),
                embedding=doc.embedding,
                authority_rank=doc.authority_rank,
                published_at=parsed_date,
            )
        )
        if end >= len(words):
            break
        start += step
        idx += 1
    return chunks


def index_corpus(
    docs: Sequence[SourceDocument],
    *,
    chunk_size_words: int = 12,
    overlap_words: int = 3,
) -> list[IndexedChunk]:
    """Chunk an entire SourceDocument collection cleanly."""
    all_chunks: list[IndexedChunk] = []
    for doc in docs:
        all_chunks.extend(
            chunk_document_with_overlap(
                doc,
                chunk_size_words=chunk_size_words,
                overlap_words=overlap_words,
            )
        )
    return all_chunks


def reorder_lost_in_middle(hits: Sequence[RetrievalHit]) -> list[RetrievalHit]:
    """Place strongest chunks at start and end edges of context window."""
    if not hits:
        return []
    left: list[RetrievalHit] = []
    right: list[RetrievalHit] = []
    for idx, hit in enumerate(hits):
        if idx % 2 == 0:
            left.append(hit)
        else:
            right.append(hit)
    right.reverse()
    return left + right


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError(f"Embedding dimension mismatch: {len(a)} != {len(b)}")
    if not a:
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b, strict=True):
        fx, fy = float(x), float(y)
        dot += fx * fy
        na += fx * fx
        nb += fy * fy
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (math.sqrt(na) * math.sqrt(nb))))


def _bm25_scores(query: str, chunks: Sequence[IndexedChunk]) -> dict[str, float]:
    q_tokens = list(dict.fromkeys(_WORD_RE.findall(query.lower())))
    if not q_tokens or not chunks:
        return {ch.chunk_id: 0.0 for ch in chunks}
    doc_toks = [_WORD_RE.findall(ch.text.lower()) for ch in chunks]
    avg_dl = sum(len(t) for t in doc_toks) / len(chunks) or 1.0
    df: Counter[str] = Counter()
    for toks in doc_toks:
        df.update(set(toks))
    n_docs = len(chunks)
    scores: dict[str, float] = {}
    for ch, toks in zip(chunks, doc_toks, strict=True):
        tf = Counter(toks)
        dl = len(toks) or 1
        s = 0.0
        for term in q_tokens:
            f = tf.get(term, 0)
            if f == 0:
                continue
            idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
            s += idf * ((f * 2.5) / (f + 1.5 * (0.25 + 0.75 * (dl / avg_dl))))
        scores[ch.chunk_id] = s
    return scores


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
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    if isinstance(top_k, bool) or top_k < 0:
        raise ValueError("top_k must be non-negative int")
    _validate_positive_int(rrf_k, "rrf_k")
    _validate_positive_int(max_chunks_per_doc, "max_chunks_per_doc")
    if top_k == 0 or not chunks:
        return []

    eligible = [ch for ch in chunks if ch.tenant == tenant]
    if not eligible:
        return []

    dense = {ch.chunk_id: _cosine(query_embedding, ch.embedding) for ch in eligible}
    lexical = _bm25_scores(query, eligible)

    dense_rank = sorted(eligible, key=lambda c: (-dense[c.chunk_id], c.chunk_id))
    lex_rank = sorted(eligible, key=lambda c: (-lexical[c.chunk_id], c.chunk_id))

    rrf: dict[str, float] = {ch.chunk_id: 0.0 for ch in eligible}
    for rank, ch in enumerate(dense_rank, start=1):
        rrf[ch.chunk_id] += 1.0 / (rrf_k + rank)
    for rank, ch in enumerate(lex_rank, start=1):
        if lexical[ch.chunk_id] > 0.0:
            rrf[ch.chunk_id] += 1.0 / (rrf_k + rank)

    sorted_hits = [
        RetrievalHit(chunk=ch, rrf_score=rrf[ch.chunk_id])
        for ch in sorted(eligible, key=lambda c: (-rrf[c.chunk_id], -dense[c.chunk_id], c.chunk_id))
    ]

    selected: list[RetrievalHit] = []
    doc_counts: dict[str, int] = {}
    for hit in sorted_hits:
        cnt = doc_counts.get(hit.chunk.doc_id, 0)
        if cnt >= max_chunks_per_doc:
            continue
        doc_counts[hit.chunk.doc_id] = cnt + 1
        selected.append(hit)
        if len(selected) >= top_k:
            break

    return reorder_lost_in_middle(selected)


def select_authoritative_sources(hits: Sequence[RetrievalHit]) -> list[RetrievalHit]:
    """Sort hits prioritizing authority_rank (asc) then published_at recency (None last)."""
    def _key(hit: RetrievalHit) -> tuple[int, int, int, float, str]:
        dt = hit.chunk.published_at
        if dt is None:
            return (hit.chunk.authority_rank, 1, 0, -hit.rrf_score, hit.chunk.chunk_id)
        return (hit.chunk.authority_rank, 0, -dt.toordinal(), -hit.rrf_score, hit.chunk.chunk_id)

    return sorted(hits, key=_key)


def split_sentences_protected(text: str) -> list[str]:
    """Split text into sentences while protecting versions (v1.2), decimals, URLs, and abbrevs."""
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return []
    stash: dict[str, str] = {}

    def _mask(match: re.Match[str]) -> str:
        tok = f"__MK_{len(stash)}__"
        stash[tok] = match.group(0)
        return tok

    masked = _URL_RE.sub(_mask, cleaned)
    masked = _VERSION_DEC_RE.sub(_mask, masked)
    masked = _ABBREV_RE.sub(_mask, masked)

    parts = re.split(r"(?<=[.!?])\s+(?=[\"'¿¡(\[]?[A-ZÁÉÍÓÚÑ0-9])", masked)
    restored: list[str] = []
    for part in parts:
        s = part.strip()
        if not s:
            continue
        for tok, orig in stash.items():
            s = s.replace(tok, orig)
        restored.append(s)
    return restored


def _extract_cites_and_claim(sentence: str) -> tuple[tuple[str, ...], str]:
    seen: set[str] = set()
    cited: list[str] = []
    for body in _BRACKET_RE.findall(sentence):
        for piece in body.split(","):
            tok = piece.strip()
            if tok and _DOC_ID_RE.fullmatch(tok) and tok not in seen:
                seen.add(tok)
                cited.append(tok)
    claim = _BRACKET_RE.sub("", sentence)
    claim = re.sub(r"\s+([.,;!?])", r"\1", claim)
    claim = " ".join(claim.split()).strip()
    return tuple(cited), claim


def verify_answer_sentences(
    answer: str,
    evidence_by_doc: Mapping[str, str],
    backend: GroundedBackendProtocol,
) -> tuple[bool, tuple[SentenceAudit, ...]]:
    """Verify every factual sentence cites valid docs and is entailed by their joint text."""
    sentences = split_sentences_protected(answer)
    if not sentences:
        return False, ()

    audits: list[SentenceAudit] = []
    for sent in sentences:
        cited, claim = _extract_cites_and_claim(sent)
        phantoms = tuple(cid for cid in cited if cid not in evidence_by_doc)
        lowered = claim.lower()

        if not cited and any(lowered.startswith(p) for p in _ABSTENTION_PREFIXES):
            audits.append(
                SentenceAudit(
                    sentence=sent,
                    cited_ids=(),
                    phantom_ids=(),
                    supported=True,
                    status="abstention",
                )
            )
            continue

        if not cited:
            audits.append(
                SentenceAudit(
                    sentence=sent,
                    cited_ids=(),
                    phantom_ids=(),
                    supported=False,
                    status="missing_citation",
                )
            )
            continue

        if phantoms:
            audits.append(
                SentenceAudit(
                    sentence=sent,
                    cited_ids=cited,
                    phantom_ids=phantoms,
                    supported=False,
                    status="phantom_citation",
                )
            )
            continue

        joint_evidence = "\n".join(evidence_by_doc[cid] for cid in cited)
        ok = bool(backend.is_supported(claim, joint_evidence))
        audits.append(
            SentenceAudit(
                sentence=sent,
                cited_ids=cited,
                phantom_ids=(),
                supported=ok,
                status="supported" if ok else "unsupported_claim",
            )
        )

    factual_count = sum(1 for a in audits if a.status != "abstention")
    all_ok = factual_count > 0 and all(a.supported for a in audits)
    return all_ok, tuple(audits)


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
    if not chunks:
        cr = 0.0
    else:
        rel_hits = sum(1 for ch in chunks if backend.is_chunk_relevant(query, ch.text))
        cr = rel_hits / len(chunks)

    if abstained:
        gr = 1.0
        ar = 1.0 if cr == 0.0 else 0.0
        overall = 1.0 if cr == 0.0 else 0.0
        return TriadReport(
            context_relevance=cr,
            groundedness=gr,
            answer_relevance=ar,
            overall_score=overall,
            vetoed=False,
            passed=(cr == 0.0),
        )

    factual = [a for a in sentence_audits if a.status != "abstention"]
    if factual:
        gr = sum(1 for a in factual if a.supported) / len(factual)
    else:
        gr = 1.0 if backend.is_supported(answer, "\n".join(c.text for c in chunks)) else 0.0

    ar = max(0.0, min(1.0, float(backend.score_answer_relevance(query, answer))))
    vetoed = gr < groundedness_veto_threshold
    if vetoed or min(gr, ar) <= 0.0:
        overall = min(gr, ar) * 0.25 if vetoed else 0.0
    else:
        harmonic = (2.0 * gr * ar) / (gr + ar)
        cr_factor = 1.0 if cr == 0.0 else (0.75 + 0.25 * cr)
        overall = min(1.0, harmonic * cr_factor)

    passed = (not vetoed) and (overall >= min_overall_score)
    return TriadReport(
        context_relevance=cr,
        groundedness=gr,
        answer_relevance=ar,
        overall_score=overall,
        vetoed=vetoed,
        passed=passed,
    )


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
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    if isinstance(delta, bool) or not math.isfinite(delta) or not (0.0 <= delta <= 1.0):
        raise ValueError("delta must be in [0.0, 1.0]")

    cleaned_q = query.strip()
    p_ret = float(backend.retrieve_probability(cleaned_q))
    if not require_citations and p_ret <= delta:
        direct_text = backend.generate_direct(cleaned_q).strip()
        ar = max(0.0, min(1.0, float(backend.score_answer_relevance(cleaned_q, direct_text))))
        triad = TriadReport(
            context_relevance=1.0,
            groundedness=1.0,
            answer_relevance=ar,
            overall_score=ar,
            vetoed=False,
            passed=ar >= 0.65,
        )
        return GroundedRAGOutput(
            query=cleaned_q,
            status="answered_direct",
            answer=direct_text,
            abstained=False,
            retrieved_used=False,
            citations_used=(),
            ordered_chunk_ids=(),
            sentence_audits=(),
            triad=triad,
        )

    hits = hybrid_prefilter_search(
        cleaned_q,
        query_embedding,
        chunks,
        tenant=tenant,
        top_k=top_k,
    )
    if prioritize_authority and hits:
        hits = reorder_lost_in_middle(select_authoritative_sources(hits))

    if not hits:
        triad_empty = TriadReport(
            context_relevance=0.0,
            groundedness=1.0,
            answer_relevance=1.0,
            overall_score=1.0,
            vetoed=False,
            passed=True,
        )
        return GroundedRAGOutput(
            query=cleaned_q,
            status="abstained_no_evidence",
            answer=abstention_message,
            abstained=True,
            retrieved_used=True,
            citations_used=(),
            ordered_chunk_ids=(),
            sentence_audits=(),
            triad=triad_empty,
        )

    ordered_chunks = [h.chunk for h in hits]
    ordered_ids = tuple(c.chunk_id for c in ordered_chunks)
    evidence_by_doc: dict[str, str] = {}
    for ch in ordered_chunks:
        prev = evidence_by_doc.get(ch.doc_id)
        evidence_by_doc[ch.doc_id] = f"{prev}\n{ch.text}" if prev else ch.text

    payload = backend.generate_cited(cleaned_q, ordered_chunks)
    if payload.abstained:
        triad_abs = evaluate_triad_metrics(
            cleaned_q, ordered_chunks, abstention_message, True, (), backend
        )
        ans = payload.answer.strip() or abstention_message
        return GroundedRAGOutput(
            query=cleaned_q,
            status="abstained_model_choice",
            answer=ans,
            abstained=True,
            retrieved_used=True,
            citations_used=(),
            ordered_chunk_ids=ordered_ids,
            sentence_audits=(),
            triad=triad_abs,
        )

    all_ok, audits = verify_answer_sentences(payload.answer, evidence_by_doc, backend)
    if not all_ok:
        triad_blocked = evaluate_triad_metrics(
            cleaned_q, ordered_chunks, abstention_message, True, audits, backend
        )
        return GroundedRAGOutput(
            query=cleaned_q,
            status="abstained_blocked_verification",
            answer=abstention_message,
            abstained=True,
            retrieved_used=True,
            citations_used=(),
            ordered_chunk_ids=ordered_ids,
            sentence_audits=audits,
            triad=triad_blocked,
        )

    used_cites: list[str] = []
    seen_c: set[str] = set()
    for a in audits:
        for cid in a.cited_ids:
            if cid not in seen_c:
                seen_c.add(cid)
                used_cites.append(cid)

    triad_ok = evaluate_triad_metrics(
        cleaned_q, ordered_chunks, payload.answer.strip(), False, audits, backend
    )
    if triad_ok.vetoed:
        return GroundedRAGOutput(
            query=cleaned_q,
            status="abstained_blocked_verification",
            answer=abstention_message,
            abstained=True,
            retrieved_used=True,
            citations_used=(),
            ordered_chunk_ids=ordered_ids,
            sentence_audits=audits,
            triad=triad_ok,
        )

    return GroundedRAGOutput(
        query=cleaned_q,
        status="answered_grounded",
        answer=payload.answer.strip(),
        abstained=False,
        retrieved_used=True,
        citations_used=tuple(used_cites),
        ordered_chunk_ids=ordered_ids,
        sentence_audits=audits,
        triad=triad_ok,
    )
