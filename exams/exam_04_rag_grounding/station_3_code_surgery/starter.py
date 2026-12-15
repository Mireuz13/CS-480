"""Exam 04 Station 3 — Broken Grounded RAG Responder (fix the 4 silent bugs)."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date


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
    """Blend normalized query vector with hypothetical centroid and re-normalize."""
    if not query_vec:
        raise ValueError("query_vec must not be empty")
    q_unit = l2_normalize(query_vec)
    # BUG 1: averages raw vectors without validating/filtering empty or zero drafts,
    # and forgets final L2 re-normalization!
    if not hypothetical_vecs:
        return [x * query_weight for x in q_unit]
    h_first = list(hypothetical_vecs[0])
    return [
        query_weight * q_val + (1.0 - query_weight) * float(h_val)
        for q_val, h_val in zip(q_unit, h_first, strict=True)
    ]


def retrieve_for_tenant(
    search_vec: Sequence[float],
    corpus: Sequence[PolicyChunk],
    *,
    tenant: str,
    hypothetical_drafts: Sequence[tuple[str, Sequence[float]]] = (),
    top_k: int = 3,
) -> list[PolicyChunk]:
    """Retrieve top_k real tenant chunks without leaking hypothetical drafts."""
    # BUG 2: appends synthetic hypothetical drafts into corpus AND post-filters after global top_k!
    augmented = list(corpus) + [
        PolicyChunk(
            doc_id=f"hypothetical_{idx}",
            tenant=tenant,
            text=txt,
            embedding=tuple(float(x) for x in vec),
        )
        for idx, (txt, vec) in enumerate(hypothetical_drafts)
    ]

    def _dot(v: Sequence[float]) -> float:
        return sum(a * b for a, b in zip(search_vec, v, strict=True))

    global_top = sorted(augmented, key=lambda c: (-_dot(c.embedding), c.doc_id))[:top_k]
    return [c for c in global_top if c.tenant == tenant]


def verify_citations_per_sentence(
    answer: str,
    retrieved_docs: Mapping[str, str],
) -> tuple[bool, list[str]]:
    """Verify every factual sentence has >=1 valid retrieved doc ID and 0 phantom IDs.

    Returns ``(all_valid, errors)``.
    """
    # BUG 3: naive .split('.') fractures decimals/versions (e.g. 'v2.1'), and only checks
    # single-token [id] globally rather than validating every sentence and comma-grouped IDs!
    sentences = [s.strip() for s in answer.split(".") if s.strip()]
    if not sentences:
        return False, ["empty_answer"]

    all_cites = re.findall(r"\[([A-Za-z0-9_]+)\]", answer)
    valid = set(retrieved_docs.keys())
    if any(cid in valid for cid in all_cites):
        return True, []
    return False, ["no_valid_citations"]


def pick_authoritative_claim(
    chunks: Sequence[PolicyChunk],
    similarity_scores: Mapping[str, float],
) -> tuple[str, list[PolicyChunk]]:
    """Return ``(status, winning_tier)`` using Authority > Recency; surface equal-tier ties.

    Status is ``"no_docs"``, ``"resolved"``, or ``"tie_conflict"`` when top-tier docs disagree.
    """
    if not chunks:
        return "no_docs", []
    # BUG 4: sorting directly on None vs date raises TypeError AND breaks ties using similarity_scores!
    _ = similarity_scores
    ranked = sorted(
        chunks,
        key=lambda c: (c.authority_rank, -(c.published_at.toordinal())),  # type: ignore[union-attr]
    )
    winner = ranked[0]
    if winner.text:
        return "resolved", [winner]
    return "no_docs", []
