"""#121 — Semantic Boundary Chunking reference solution."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

_URL_RE = re.compile(r"https?://\S+")
_VER_DEC_RE = re.compile(r"(?:[Vv]?\d+(?:\.\d+)+)")
_ABBR_RE = re.compile(r"\b(?:ej\.|dr\.|dra\.|sr\.|sra\.|etc\.|vs\.|u\.s\.|ee\.uu\.)", re.I)


class SentenceEmbedderProtocol(Protocol):
    """Protocol for embedding individual sentences into dense vectors."""

    def embed_sentences(self, sentences: Sequence[str]) -> Sequence[Sequence[float]]:
        """Return one dense embedding vector per sentence in ``sentences``."""
        ...


@dataclass(frozen=True, slots=True)
class SemanticChunk:
    """Coherent semantic segment built from contiguous sentences."""

    chunk_index: int
    sentences: tuple[str, ...]
    text: str
    char_count: int


def split_sentences_safe(text: str) -> list[str]:
    """Split text into sentences protecting versions, decimals, URLs, and abbreviations."""
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return []
    stash: dict[str, str] = {}

    def _stash(m: re.Match[str]) -> str:
        tok = f"__PR_{len(stash)}__"
        stash[tok] = m.group(0)
        return tok

    masked = _URL_RE.sub(_stash, cleaned)
    masked = _VER_DEC_RE.sub(_stash, masked)
    masked = _ABBR_RE.sub(_stash, masked)
    parts = re.split(r"(?<=[.!?])\s+(?=[\"'¿¡(\[]?[A-ZÁÉÍÓÚÑ0-9])", masked)
    out: list[str] = []
    for p in parts:
        s = p.strip()
        if not s:
            continue
        for tok, orig in stash.items():
            s = s.replace(tok, orig)
        out.append(s)
    return out


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError(f"Sentence vector dimension mismatch: {len(a)} != {len(b)}")
    if not a:
        raise ValueError("Sentence vector must not be empty")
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


def adjacent_similarities(vectors: Sequence[Sequence[float]]) -> list[float]:
    """Compute cosine similarity cos(v[i], v[i+1]) for each consecutive pair."""
    if len(vectors) < 2:
        return []
    return [_cosine(vectors[i], vectors[i + 1]) for i in range(len(vectors) - 1)]


def _percentile_cutoff(values: Sequence[float], pct: float) -> float:
    sorted_vals = sorted(values)
    idx = int(math.floor((pct / 100.0) * (len(sorted_vals) - 1)))
    idx = max(0, min(len(sorted_vals) - 1, idx))
    return sorted_vals[idx]


def semantic_chunk_text(
    text: str,
    embedder: SentenceEmbedderProtocol,
    *,
    similarity_threshold: float | None = 0.45,
    valley_percentile: float = 25.0,
    min_sentences_per_chunk: int = 1,
    max_chars_per_chunk: int = 500,
) -> list[SemanticChunk]:
    """Segment text at semantic topic transitions while honoring min/max chunk size guards."""
    if not isinstance(text, str) or not text.strip():
        return []
    if isinstance(min_sentences_per_chunk, bool) or min_sentences_per_chunk <= 0:
        raise ValueError("min_sentences_per_chunk must be positive int")
    if isinstance(max_chars_per_chunk, bool) or max_chars_per_chunk <= 0:
        raise ValueError("max_chars_per_chunk must be positive int")
    if isinstance(valley_percentile, bool) or not (0.0 <= valley_percentile <= 100.0):
        raise ValueError("valley_percentile must be in [0.0, 100.0]")
    if similarity_threshold is not None and (
        isinstance(similarity_threshold, bool)
        or not (-1.0 <= similarity_threshold <= 1.0)
    ):
        raise ValueError("similarity_threshold must be in [-1.0, 1.0]")

    sentences = split_sentences_safe(text)
    if not sentences:
        return []
    if len(sentences) == 1:
        only = sentences[0]
        return [SemanticChunk(0, (only,), only, len(only))]

    vectors = list(embedder.embed_sentences(sentences))
    if len(vectors) != len(sentences):
        raise ValueError(
            f"Embedder returned {len(vectors)} vectors for {len(sentences)} sentences"
        )
    sims = adjacent_similarities(vectors)

    max_sim = max(sims)
    cutoff = (
        float(similarity_threshold)
        if similarity_threshold is not None
        else _percentile_cutoff(sims, valley_percentile)
    )

    chunks: list[SemanticChunk] = []
    current: list[str] = [sentences[0]]
    current_chars = len(sentences[0])

    for i in range(1, len(sentences)):
        next_sent = sentences[i]
        sim_to_next = sims[i - 1]
        projected_chars = current_chars + 1 + len(next_sent)

        exceeds_max = projected_chars > max_chars_per_chunk
        if similarity_threshold is not None:
            is_valley = sim_to_next < cutoff
        else:
            is_valley = (sim_to_next <= cutoff) and (sim_to_next < max_sim)
        semantic_drop = is_valley and len(current) >= min_sentences_per_chunk

        if exceeds_max or semantic_drop:
            joined = " ".join(current)
            chunks.append(
                SemanticChunk(
                    chunk_index=len(chunks),
                    sentences=tuple(current),
                    text=joined,
                    char_count=len(joined),
                )
            )
            current = [next_sent]
            current_chars = len(next_sent)
        else:
            current.append(next_sent)
            current_chars = projected_chars

    if current:
        joined = " ".join(current)
        chunks.append(
            SemanticChunk(
                chunk_index=len(chunks),
                sentences=tuple(current),
                text=joined,
                char_count=len(joined),
            )
        )
    return chunks
