"""#122 — ColBERT Late Interaction (MaxSim) reference solution."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TokenDocument:
    """Document represented by its sequence of per-token embeddings."""

    doc_id: str
    text: str
    token_embeddings: tuple[tuple[float, ...], ...]
    token_mask: tuple[bool, ...] | None = None


@dataclass(frozen=True, slots=True)
class ColBERTMatch:
    """Ranked ColBERT match with per-query-token alignment trace."""

    doc_id: str
    score: float
    per_token_max_sims: tuple[float, ...]
    best_doc_token_indices: tuple[int | None, ...]
    text: str


def normalize_token_matrix(
    vectors: Sequence[Sequence[float]],
    mask: Sequence[bool] | None = None,
) -> list[tuple[int, list[float]]]:
    """L2-normalize non-padded token vectors, returning ``(original_idx, unit_vec)``."""
    if mask is not None and len(mask) != len(vectors):
        raise ValueError(
            f"Mask length {len(mask)} does not match token sequence length {len(vectors)}"
        )
    if not vectors:
        return []

    expected_dim: int | None = None
    normalized: list[tuple[int, list[float]]] = []
    for idx, vec in enumerate(vectors):
        if expected_dim is None:
            expected_dim = len(vec)
            if expected_dim == 0:
                raise ValueError("Token embedding dimension must be > 0")
        elif len(vec) != expected_dim:
            raise ValueError(
                f"Inconsistent token embedding dimension at index {idx}: "
                f"{len(vec)} != {expected_dim}"
            )
        if mask is not None and not mask[idx]:
            continue
        floats = [float(x) for x in vec]
        norm = math.sqrt(sum(x * x for x in floats))
        if norm == 0.0:
            normalized.append((idx, [0.0 for _ in floats]))
        else:
            normalized.append((idx, [x / norm for x in floats]))
    return normalized


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def maxsim_score(
    query_tokens: Sequence[Sequence[float]],
    doc_tokens: Sequence[Sequence[float]],
    *,
    query_mask: Sequence[bool] | None = None,
    doc_mask: Sequence[bool] | None = None,
) -> tuple[float, tuple[float, ...], tuple[int | None, ...]]:
    """Compute ColBERT MaxSim score plus per-query-token max sims and best doc indices."""
    norm_q = normalize_token_matrix(query_tokens, query_mask)
    norm_d = normalize_token_matrix(doc_tokens, doc_mask)

    if query_tokens and doc_tokens:
        q_dim = len(query_tokens[0])
        d_dim = len(doc_tokens[0])
        if q_dim != d_dim:
            raise ValueError(
                f"Query and document token dimension mismatch: {q_dim} != {d_dim}"
            )

    if not norm_q or not norm_d:
        return 0.0, (), ()

    q_dim = len(norm_q[0][1])
    d_dim = len(norm_d[0][1])
    if q_dim != d_dim:
        raise ValueError(
            f"Query and document token dimension mismatch: {q_dim} != {d_dim}"
        )

    per_token_max: list[float] = []
    best_indices: list[int | None] = []
    total = 0.0

    for _, q_vec in norm_q:
        best_sim = -math.inf
        best_doc_idx: int | None = None
        for doc_idx, d_vec in norm_d:
            sim = max(-1.0, min(1.0, _dot(q_vec, d_vec)))
            if sim > best_sim:
                best_sim = sim
                best_doc_idx = doc_idx
        per_token_max.append(best_sim)
        best_indices.append(best_doc_idx)
        total += best_sim

    return total, tuple(per_token_max), tuple(best_indices)


def rank_colbert(
    query_tokens: Sequence[Sequence[float]],
    documents: Sequence[TokenDocument],
    *,
    query_mask: Sequence[bool] | None = None,
    top_k: int = 5,
) -> list[ColBERTMatch]:
    """Score and rank TokenDocument entries using ColBERT MaxSim."""
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0:
        raise ValueError(f"top_k must be a non-negative integer, got {top_k!r}")

    norm_q = normalize_token_matrix(query_tokens, query_mask)
    if top_k == 0 or not documents:
        # Still validate query_mask/dims above before returning empty on top_k == 0.
        return []

    matches: list[ColBERTMatch] = []
    for doc in documents:
        score, per_tok, best_idxs = maxsim_score(
            query_tokens,
            doc.token_embeddings,
            query_mask=query_mask,
            doc_mask=doc.token_mask,
        )
        matches.append(
            ColBERTMatch(
                doc_id=doc.doc_id,
                score=score,
                per_token_max_sims=per_tok,
                best_doc_token_indices=best_idxs,
                text=doc.text,
            )
        )

    matches.sort(key=lambda m: (-m.score, m.doc_id))
    _ = norm_q
    return matches[:top_k]
