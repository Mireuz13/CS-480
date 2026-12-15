"""#09 — Broken RAG System (DEBUG EXERCISE: contains silent production bugs)."""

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
    """Deterministic PyTorch-style token encoder with an inference train/eval dropout trap."""

    def __init__(self, dim: int = 8, dropout_p: float = 0.35, seed: int = 42) -> None:
        self.dim = dim
        self.dropout_p = dropout_p
        self.training: bool = True  # BUG 1: stays in train mode unless eval() is enforced!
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
            # Deterministic semantic buckets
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

        # Pad remainder with adversarial non-zero noise at masked-out positions (<pad>)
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
    """Pool token representations using attention_mask and optional L2 normalization."""
    if not hidden_states or len(hidden_states) != len(attention_mask):
        raise ValueError("hidden_states and attention_mask must be non-empty and aligned")
    dim = len(hidden_states[0])
    # BUG 2: averages over ALL rows including <pad> noise and ignores normalize_l2!
    _ = normalize_l2
    pooled = [
        sum(row[d] for row in hidden_states) / len(hidden_states)
        for d in range(dim)
    ]
    return pooled


def chunk_text_with_overlap(
    text: str,
    *,
    chunk_size_words: int = 6,
    overlap_words: int = 2,
) -> list[str]:
    """Split text into overlapping word windows so boundary facts are never severed."""
    words = text.split()
    if not words:
        return []
    # BUG 3: ignores overlap_words completely (uses step = chunk_size_words)!
    _ = overlap_words
    return [
        " ".join(words[i : i + chunk_size_words])
        for i in range(0, len(words), chunk_size_words)
    ]


def reorder_lost_in_middle(chunks: Sequence[IndexedChunk]) -> list[IndexedChunk]:
    """Arrange ranked chunks with top evidence at context edges."""
    # BUG 4b: leaves chunks sequentially sorted instead of U-shaped edge placement.
    return list(chunks)


class BrokenRAGPipeline:
    """RAG pipeline suffering from train-mode dropout, unmasked pooling, zero overlap, and post-filtering."""

    def __init__(self, encoder: ToyNeuralEncoder | None = None) -> None:
        self.encoder = encoder if encoder is not None else ToyNeuralEncoder()
        self.chunks: list[IndexedChunk] = []

    def encode_query(self, query: str) -> list[float]:
        """Encode query text into a dense retrieval vector."""
        # BUG 1: does NOT enforce eval() mode!
        hidden, mask = self.encoder.token_embeddings(query)
        return masked_mean_pooling(hidden, mask, normalize_l2=True)

    def index_documents(
        self,
        docs: Sequence[RawDocument],
        *,
        chunk_size_words: int = 6,
        overlap_words: int = 2,
    ) -> int:
        """Chunk and index all documents into the store."""
        self.chunks.clear()
        for doc in docs:
            pieces = chunk_text_with_overlap(
                doc.text,
                chunk_size_words=chunk_size_words,
                overlap_words=overlap_words,
            )
            for idx, piece in enumerate(pieces):
                hidden, mask = self.encoder.token_embeddings(piece)
                vec = masked_mean_pooling(hidden, mask, normalize_l2=True)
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
        """Retrieve top_k chunks for the requested tenant ordered for LLM context."""
        if not query.strip():
            raise ValueError("query must not be empty")
        if isinstance(top_k, bool) or top_k < 0:
            raise ValueError("top_k must be non-negative int")
        if top_k == 0 or not self.chunks:
            return []

        q_vec = self.encode_query(query)

        def _score(vec: Sequence[float]) -> float:
            raw = sum(a * b for a, b in zip(q_vec, vec, strict=True))
            return raw if math.isfinite(raw) else 0.0

        # BUG 4: Post-filters AFTER taking global top_k!
        global_top = sorted(
            self.chunks,
            key=lambda c: (-_score(c.embedding), c.chunk_id),
        )[:top_k]
        tenant_filtered = [c for c in global_top if c.tenant == tenant]
        return reorder_lost_in_middle(tenant_filtered)
