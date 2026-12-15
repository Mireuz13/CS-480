"""Exam 04 Station 3 — Reference solution repairing all 4 silent RAG bugs."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

_URL_RE = re.compile(r"https?://\S+")
_VERSION_DEC_RE = re.compile(r"(?:[Vv]?\d+(?:\.\d+)+)")
_ABBREV_RE = re.compile(r"\b(?:ej\.|dr\.|etc\.|u\.s\.|ee\.uu\.)", re.I)
_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_DOC_ID_RE = re.compile(r"[A-Za-z0-9_.:-]+")


@dataclass(frozen=True, slots=True)
class PolicyChunk:
    """Tenant-scoped document chunk with authority and optional publication date."""

    doc_id: str
    tenant: str
    text: str
    embedding: tuple[float, ...]
    authority_rank: int = 1
    published_at: date | None = None


def l2_normalize(vec: Sequence[float]) -> list[float]:
    """L2-normalize ``vec``, returning zeros if norm is zero."""
    if not vec:
        raise ValueError("vector must not be empty")
    floats = [float(x) for x in vec]
    norm = math.sqrt(sum(x * x for x in floats))
    if norm == 0.0:
        return [0.0 for _ in floats]
    return [x / norm for x in floats]


def build_hyde_vector(
    query_vec: Sequence[float],
    hypothetical_vecs: Sequence[Sequence[float]],
    *,
    query_weight: float = 0.5,
) -> list[float]:
    """Blend normalized query vector with valid hypothetical centroid and L2-normalize."""
    if not query_vec:
        raise ValueError("query_vec must not be empty")
    if isinstance(query_weight, bool) or not (0.0 <= query_weight <= 1.0):
        raise ValueError("query_weight must be in [0.0, 1.0]")

    q_unit = l2_normalize(query_vec)
    if all(v == 0.0 for v in q_unit):
        raise ValueError("query_vec must have non-zero norm")
    dim = len(q_unit)

    valid_hypo: list[list[float]] = []
    for raw in hypothetical_vecs:
        if len(raw) != dim:
            raise ValueError(f"Hypothetical vector dimension mismatch: {len(raw)} != {dim}")
        unit = l2_normalize(raw)
        if any(v != 0.0 for v in unit):
            valid_hypo.append(unit)

    if not valid_hypo or query_weight == 1.0:
        return q_unit

    centroid = l2_normalize(
        [sum(vec[i] for vec in valid_hypo) / len(valid_hypo) for i in range(dim)]
    )
    if all(v == 0.0 for v in centroid):
        return q_unit

    blended = l2_normalize(
        [
            query_weight * q_val + (1.0 - query_weight) * c_val
            for q_val, c_val in zip(q_unit, centroid, strict=True)
        ]
    )
    if all(v == 0.0 for v in blended):
        return q_unit
    return blended


def retrieve_for_tenant(
    search_vec: Sequence[float],
    corpus: Sequence[PolicyChunk],
    *,
    tenant: str,
    hypothetical_drafts: Sequence[tuple[str, Sequence[float]]] = (),
    top_k: int = 3,
) -> list[PolicyChunk]:
    """Pre-filter real corpus by tenant, ignore ephemeral drafts, and rank top_k."""
    _ = hypothetical_drafts  # Ephemeral query aid only — NEVER indexed as real evidence.
    if isinstance(top_k, bool) or top_k < 0:
        raise ValueError("top_k must be non-negative int")
    if top_k == 0 or not corpus:
        return []

    s_unit = l2_normalize(search_vec)
    eligible = [chunk for chunk in corpus if chunk.tenant == tenant]
    if not eligible:
        return []

    def _cosine(vec: Sequence[float]) -> float:
        if len(vec) != len(s_unit):
            raise ValueError("Document vector dimension mismatch")
        d_unit = l2_normalize(vec)
        return sum(a * b for a, b in zip(s_unit, d_unit, strict=True))

    ranked = sorted(eligible, key=lambda c: (-_cosine(c.embedding), c.doc_id))
    return ranked[:top_k]


def _split_protected(text: str) -> list[str]:
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return []
    stash: dict[str, str] = {}

    def _keep(m: re.Match[str]) -> str:
        tok = f"__MK_{len(stash)}__"
        stash[tok] = m.group(0)
        return tok

    masked = _URL_RE.sub(_keep, cleaned)
    masked = _VERSION_DEC_RE.sub(_keep, masked)
    masked = _ABBREV_RE.sub(_keep, masked)
    raw = re.split(r"(?<=[.!?])\s+(?=[\"'¿¡(\[]?[A-ZÁÉÍÓÚÑ0-9])", masked)
    out: list[str] = []
    for part in raw:
        s = part.strip()
        if not s:
            continue
        for k, v in stash.items():
            s = s.replace(k, v)
        out.append(s)
    return out


def verify_citations_per_sentence(
    answer: str,
    retrieved_docs: Mapping[str, str],
) -> tuple[bool, list[str]]:
    """Verify every factual sentence has >=1 valid retrieved doc ID and 0 phantom IDs."""
    sentences = _split_protected(answer)
    if not sentences:
        return False, ["empty_answer"]

    valid = set(retrieved_docs.keys())
    errors: list[str] = []
    for idx, sent in enumerate(sentences):
        cites: list[str] = []
        for body in _BRACKET_RE.findall(sent):
            for part in body.split(","):
                tok = part.strip()
                if tok and _DOC_ID_RE.fullmatch(tok):
                    cites.append(tok)
        if not cites:
            errors.append(f"sentence_{idx}:missing_citation")
            continue
        phantoms = [cid for cid in cites if cid not in valid]
        if phantoms:
            errors.append(f"sentence_{idx}:phantom_citation:{','.join(phantoms)}")

    return len(errors) == 0, errors


def pick_authoritative_claim(
    chunks: Sequence[PolicyChunk],
    similarity_scores: Mapping[str, float],
) -> tuple[str, list[PolicyChunk]]:
    """Return ``(status, winning_tier)`` using Authority > Recency; surface equal-tier ties."""
    _ = similarity_scores  # Cosine similarity must NEVER break authoritative/date conflicts.
    if not chunks:
        return "no_docs", []

    def _key(c: PolicyChunk) -> tuple[int, int, int, str]:
        if c.published_at is None:
            return (c.authority_rank, 1, 0, c.doc_id)
        return (c.authority_rank, 0, -c.published_at.toordinal(), c.doc_id)

    sorted_chunks = sorted(chunks, key=_key)
    top_tier_sig = _key(sorted_chunks[0])[:3]
    top_tier = [c for c in sorted_chunks if _key(c)[:3] == top_tier_sig]

    distinct_texts = {" ".join(c.text.strip().lower().split()) for c in top_tier}
    if len(distinct_texts) > 1:
        return "tie_conflict", top_tier
    return "resolved", top_tier
