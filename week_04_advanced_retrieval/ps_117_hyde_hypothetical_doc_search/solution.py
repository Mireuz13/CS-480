"""#117 — Hypothetical Document Embeddings (HyDE) reference solution."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


class HypotheticalDocGenerator(Protocol):
    """Protocol for generating hypothetical answer passages from a user query."""

    def generate(self, query: str, num_docs: int) -> Sequence[str]:
        """Return up to ``num_docs`` hypothetical passage strings."""
        ...


class TextEmbedder(Protocol):
    """Protocol for embedding text into a dense floating-point vector."""

    def embed(self, text: str) -> Sequence[float]:
        """Return a dense embedding vector for ``text``."""
        ...


@dataclass(frozen=True, slots=True)
class IndexedDoc:
    """Real document stored in the retrieval index."""

    doc_id: str
    text: str
    embedding: tuple[float, ...]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class HyDEHit:
    """Single real retrieved document returned by HyDE search."""

    doc_id: str
    score: float
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class HyDESearchResult:
    """Output bundle with retrieved real hits and ephemeral HyDE diagnostics."""

    query: str
    search_vector: tuple[float, ...]
    hypothetical_docs: tuple[str, ...]
    hits: list[HyDEHit]
    used_fallback: bool


def _validate_non_bool_non_negative(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")


def l2_normalize(vector: Sequence[float]) -> list[float]:
    """Return the L2-normalized vector, or all zeros if the norm is zero."""
    if not vector:
        raise ValueError("vector must not be empty")
    floats = [float(x) for x in vector]
    norm = math.sqrt(sum(x * x for x in floats))
    if norm == 0.0:
        return [0.0 for _ in floats]
    return [x / norm for x in floats]


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity in [-1, 1], raising ValueError on dimension mismatch."""
    if len(vec_a) != len(vec_b):
        raise ValueError(
            f"Vector dimension mismatch: {len(vec_a)} != {len(vec_b)}"
        )
    if not vec_a:
        raise ValueError("Vectors must not be empty")
    dot = 0.0
    norm_a_sq = 0.0
    norm_b_sq = 0.0
    for a_val, b_val in zip(vec_a, vec_b, strict=True):
        fa = float(a_val)
        fb = float(b_val)
        dot += fa * fb
        norm_a_sq += fa * fa
        norm_b_sq += fb * fb
    if norm_a_sq == 0.0 or norm_b_sq == 0.0:
        return 0.0
    raw = dot / (math.sqrt(norm_a_sq) * math.sqrt(norm_b_sq))
    return max(-1.0, min(1.0, raw))


def build_hyde_query_vector(
    query: str,
    hypothetical_docs: Sequence[str],
    embedder: TextEmbedder,
    *,
    query_weight: float = 0.5,
) -> tuple[list[float], bool]:
    """Blend unit query vector and unit hypothetical centroid, then L2-normalize."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if isinstance(query_weight, bool) or not (0.0 <= query_weight <= 1.0):
        raise ValueError(
            f"query_weight must be in [0.0, 1.0], got {query_weight!r}"
        )

    raw_q = embedder.embed(query.strip())
    q_unit = l2_normalize(raw_q)
    if all(v == 0.0 for v in q_unit):
        raise ValueError("query embedding must have non-zero norm")
    dim = len(q_unit)

    valid_hypo_vecs: list[list[float]] = []
    for doc in hypothetical_docs:
        cleaned = doc.strip() if isinstance(doc, str) else ""
        if not cleaned:
            continue
        raw_h = embedder.embed(cleaned)
        if len(raw_h) != dim:
            raise ValueError(
                f"Hypothetical doc embedding dimension mismatch: {len(raw_h)} != {dim}"
            )
        h_unit = l2_normalize(raw_h)
        if any(v != 0.0 for v in h_unit):
            valid_hypo_vecs.append(h_unit)

    if not valid_hypo_vecs:
        return q_unit, True

    # Compute mean of unit hypothetical vectors, then normalize its direction before blending.
    hypo_mean = [
        sum(vec[i] for vec in valid_hypo_vecs) / len(valid_hypo_vecs)
        for i in range(dim)
    ]
    hypo_unit = l2_normalize(hypo_mean)
    if all(v == 0.0 for v in hypo_unit):
        return q_unit, True

    hypo_weight = 1.0 - query_weight
    blended = [
        query_weight * q_val + hypo_weight * h_val
        for q_val, h_val in zip(q_unit, hypo_unit, strict=True)
    ]
    final_vec = l2_normalize(blended)
    if all(v == 0.0 for v in final_vec):
        # Opposite query and hypothetical vectors with equal weight cancel out; anchor wins.
        return q_unit, True
    return final_vec, False


def hyde_search(
    query: str,
    corpus: Sequence[IndexedDoc],
    generator: HypotheticalDocGenerator,
    embedder: TextEmbedder,
    *,
    top_k: int = 5,
    num_hypothetical_docs: int = 1,
    query_weight: float = 0.5,
) -> HyDESearchResult:
    """Retrieve top-k real documents using HyDE without leaking drafts into hits."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    _validate_non_bool_non_negative(top_k, "top_k")
    _validate_non_bool_non_negative(num_hypothetical_docs, "num_hypothetical_docs")
    if isinstance(query_weight, bool) or not (0.0 <= query_weight <= 1.0):
        raise ValueError(
            f"query_weight must be in [0.0, 1.0], got {query_weight!r}"
        )

    cleaned_query = query.strip()
    if top_k == 0 or not corpus:
        return HyDESearchResult(
            query=cleaned_query,
            search_vector=(),
            hypothetical_docs=(),
            hits=[],
            used_fallback=True,
        )

    if num_hypothetical_docs == 0:
        drafts: tuple[str, ...] = ()
    else:
        raw_drafts = generator.generate(cleaned_query, num_hypothetical_docs)
        drafts = tuple(
            d.strip() for d in raw_drafts[:num_hypothetical_docs] if isinstance(d, str) and d.strip()
        )

    search_vec, used_fallback = build_hyde_query_vector(
        cleaned_query,
        drafts,
        embedder,
        query_weight=query_weight,
    )

    scored: list[HyDEHit] = []
    for doc in corpus:
        score = cosine_similarity(search_vec, doc.embedding)
        scored.append(
            HyDEHit(
                doc_id=doc.doc_id,
                score=score,
                text=doc.text,
                metadata=dict(doc.metadata),
            )
        )

    scored.sort(key=lambda hit: (-hit.score, hit.doc_id))
    return HyDESearchResult(
        query=cleaned_query,
        search_vector=tuple(search_vec),
        hypothetical_docs=drafts,
        hits=scored[:top_k],
        used_fallback=used_fallback,
    )
