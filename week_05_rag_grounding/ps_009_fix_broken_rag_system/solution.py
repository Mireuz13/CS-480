"""#09 — Fixed RAG System reference solution."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class RawDocument:
    """Raw multi-paragraph document indexed for a tenant."""

    doc_id: str
    tenant: str
    text: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class IndexedChunk:
    """Tokenized chunk paired with its precomputed embedding vector."""

    chunk_id: str
    doc_id: str
    tenant: str
    text: str
    embedding: tuple[float, ...]


class ToyNeuralEncoder:
    """Deterministic PyTorch-style token encoder supporting eval/train modes."""

    def __init__(self, dim: int = 8, dropout_p: float = 0.35, seed: int = 42) -> None:
        self.dim = dim
        self.dropout_p = dropout_p
        self.training: bool = True
        self._rng = random.Random(seed)

    def eval(self) -> ToyNeuralEncoder:
        """Switch encoder to deterministic evaluation mode."""
        self.training = False
        return self

    def train(self, mode: bool = True) -> ToyNeuralEncoder:
        """Switch encoder mode."""
        self.training = mode
        return self

    def token_embeddings(self, text: str, max_len: int = 12) -> tuple[list[list[float]], list[int]]:
        """Encode words to fixed-dim token matrix + attention_mask (1=real, 0=<pad>)."""
        words = [w.lower() for w in text.split()[:max_len]]
        hidden: list[list[float]] = []
        mask: list[int] = []

        for w in words:
            vec = [0.0] * self.dim
            for ch in w:
                idx = ord(ch) % self.dim
                vec[idx] += 1.0
            if self.training and self.dropout_p > 0.0:
                scale = 1.0 / (1.0 - self.dropout_p)
                vec = [
                    0.0 if self._rng.random() < self.dropout_p else val * scale
                    for val in vec
                ]
            hidden.append(vec)
            mask.append(1)

        while len(hidden) < max_len:
            hidden.append([10.0] * self.dim)
            mask.append(0)

        return hidden, mask


def masked_mean_pooling(
    hidden_states: Sequence[Sequence[float]],
    attention_mask: Sequence[int],
    *,
    normalize_l2: bool = True,
) -> list[float]:
    """Pool only real tokens (mask==1) and safely L2-normalize."""
    if not hidden_states or len(hidden_states) != len(attention_mask):
        raise ValueError("hidden_states and attention_mask must be non-empty and aligned")
    dim = len(hidden_states[0])
    if dim == 0:
        raise ValueError("token hidden dimension must be positive")

    accum = [0.0] * dim
    active_count = 0
    for row, m in zip(hidden_states, attention_mask, strict=True):
        if len(row) != dim:
            raise ValueError("inconsistent hidden_state token dimension")
        if m:
            active_count += 1
            for d, val in enumerate(row):
                accum[d] += float(val)

    if active_count == 0:
        return [0.0] * dim

    pooled = [v / active_count for v in accum]
    if not normalize_l2:
        return pooled

    norm = math.sqrt(sum(v * v for v in pooled))
    if norm == 0.0:
        return [0.0] * dim
    return [v / norm for v in pooled]


def chunk_text_with_overlap(
    text: str,
    *,
    chunk_size_words: int = 6,
    overlap_words: int = 2,
) -> list[str]:
    """Split text into overlapping word windows preserving boundary spans."""
    if isinstance(chunk_size_words, bool) or chunk_size_words <= 0:
        raise ValueError("chunk_size_words must be a positive integer")
    if isinstance(overlap_words, bool) or overlap_words < 0 or overlap_words >= chunk_size_words:
        raise ValueError("overlap_words must satisfy 0 <= overlap_words < chunk_size_words")

    words = text.split()
    if not words:
        return []
    if len(words) <= chunk_size_words:
        return [" ".join(words)]

    step = chunk_size_words - overlap_words
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = start + chunk_size_words
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start += step
    return chunks


def reorder_lost_in_middle(chunks: Sequence[IndexedChunk]) -> list[IndexedChunk]:
    """Arrange ranked chunks with strongest evidence at start and end edges."""
    if not chunks:
        return []
    left: list[IndexedChunk] = []
    right: list[IndexedChunk] = []
    for idx, ch in enumerate(chunks):
        if idx % 2 == 0:
            left.append(ch)
        else:
            right.append(ch)
    right.reverse()
    return left + right


class BrokenRAGPipeline:
    """Repaired RAG pipeline enforcing eval(), masked L2 pooling, overlap, pre-filtering, and U-order."""

    def __init__(self, encoder: ToyNeuralEncoder | None = None) -> None:
        self.encoder = encoder if encoder is not None else ToyNeuralEncoder()
        self.encoder.eval()
        self.chunks: list[IndexedChunk] = []

    def _encode_deterministic(self, text: str) -> list[float]:
        was_training = self.encoder.training
        self.encoder.eval()
        try:
            hidden, mask = self.encoder.token_embeddings(text)
            return masked_mean_pooling(hidden, mask, normalize_l2=True)
        finally:
            self.encoder.train(was_training)

    def encode_query(self, query: str) -> list[float]:
        """Deterministically encode query text into an L2-normalized embedding."""
        return self._encode_deterministic(query)

    def index_documents(
        self,
        docs: Sequence[RawDocument],
        *,
        chunk_size_words: int = 6,
        overlap_words: int = 2,
    ) -> int:
        """Chunk and deterministically index all documents into the store."""
        self.chunks.clear()
        for doc in docs:
            pieces = chunk_text_with_overlap(
                doc.text,
                chunk_size_words=chunk_size_words,
                overlap_words=overlap_words,
            )
            for idx, piece in enumerate(pieces):
                vec = self._encode_deterministic(piece)
                self.chunks.append(
                    IndexedChunk(
                        chunk_id=f"{doc.doc_id}::c{idx}",
                        doc_id=doc.doc_id,
                        tenant=doc.tenant,
                        text=piece,
                        embedding=tuple(vec),
                    )
                )
        return len(self.chunks)

    def search(
        self,
        query: str,
        *,
        tenant: str,
        top_k: int = 3,
    ) -> list[IndexedChunk]:
        """Pre-filter by tenant, rank top_k deterministically, and arrange U-shaped edges."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must not be empty")
        if isinstance(top_k, bool) or top_k < 0:
            raise ValueError("top_k must be non-negative int")
        if top_k == 0 or not self.chunks:
            return []

        eligible = [c for c in self.chunks if c.tenant == tenant]
        if not eligible:
            return []

        q_vec = self.encode_query(query.strip())

        def _cosine(vec: Sequence[float]) -> float:
            q_norm = math.sqrt(sum(a * a for a in q_vec))
            v_norm = math.sqrt(sum(b * b for b in vec))
            if q_norm == 0.0 or v_norm == 0.0:
                return 0.0
            dot = sum(a * b for a, b in zip(q_vec, vec, strict=True))
            return dot / (q_norm * v_norm)

        ranked = sorted(
            eligible,
            key=lambda c: (-_cosine(c.embedding), c.chunk_id),
        )[:top_k]
        return reorder_lost_in_middle(ranked)
