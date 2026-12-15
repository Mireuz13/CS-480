"""#122 — ColBERT Late Interaction (MaxSim) in pure stdlib."""

from __future__ import annotations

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
    raise NotImplementedError("Implement per-token L2 normalization with padding mask support.")


def maxsim_score(
    query_tokens: Sequence[Sequence[float]],
    doc_tokens: Sequence[Sequence[float]],
    *,
    query_mask: Sequence[bool] | None = None,
    doc_mask: Sequence[bool] | None = None,
) -> tuple[float, tuple[float, ...], tuple[int | None, ...]]:
    """Compute ColBERT MaxSim score plus per-query-token max sims and best doc indices."""
    raise NotImplementedError("Implement ColBERT MaxSim late-interaction scoring.")


def rank_colbert(
    query_tokens: Sequence[Sequence[float]],
    documents: Sequence[TokenDocument],
    *,
    query_mask: Sequence[bool] | None = None,
    top_k: int = 5,
) -> list[ColBERTMatch]:
    """Score and rank TokenDocument entries using ColBERT MaxSim."""
    raise NotImplementedError("Implement ColBERT ranking over TokenDocument corpus.")
