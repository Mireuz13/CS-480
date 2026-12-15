from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True, slots=True)
class CacheLookupResult:
    """Result returned by SemanticResponseCache.lookup_or_generate."""

    response: str
    cache_hit: bool
    similarity: float
    matched_namespace: str


@dataclass(slots=True)
class _CacheEntry:
    entry_id: str
    namespace: str
    query: str
    vec: np.ndarray
    response: str
    created_at: float


class TextEmbedder(Protocol):
    """Produces fixed-dimensional float vectors for text strings."""

    def embed(self, text: str) -> list[float]:
        """Compute embedding vector for text."""
        ...


class SemanticResponseCache:
    """Tenant-isolated, TTL-bounded, LRU-evicted semantic response cache."""

    def __init__(
        self,
        embedder: TextEmbedder,
        *,
        similarity_threshold: float = 0.90,
        ttl_seconds: float = 3600.0,
        max_entries: int = 128,
    ) -> None:
        if not (0.0 < similarity_threshold <= 1.0):
            raise ValueError("similarity_threshold must be in (0.0, 1.0]")
        if ttl_seconds <= 0.0 or max_entries < 1:
            raise ValueError("ttl_seconds and max_entries must be positive")
        self.embedder = embedder
        self.similarity_threshold = similarity_threshold
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._entries: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._seq = 0
        self.hits = 0
        self.misses = 0

    @staticmethod
    def _normalize(raw: list[float]) -> np.ndarray:
        arr = np.asarray(raw, dtype=np.float64)
        norm = float(np.linalg.norm(arr))
        if norm == 0.0:
            return arr
        return arr / norm

    def _evict_expired(self, now: float) -> None:
        expired_ids = [
            eid
            for eid, entry in self._entries.items()
            if (now - entry.created_at) > self.ttl_seconds
        ]
        for eid in expired_ids:
            del self._entries[eid]

    def lookup_or_generate(
        self,
        query: str,
        namespace: str,
        model_fn: Callable[[str], str],
        *,
        now: float = 0.0,
    ) -> CacheLookupResult:
        """Return cached response on namespace-isolated semantic hit, or compute & store on miss."""
        self._evict_expired(now)
        q_vec = self._normalize(self.embedder.embed(query))

        best_id: str | None = None
        best_sim = -1.0
        for eid, entry in self._entries.items():
            if entry.namespace != namespace:
                continue
            sim = float(np.dot(q_vec, entry.vec))
            if sim > best_sim:
                best_sim = sim
                best_id = eid

        if best_id is not None and best_sim >= self.similarity_threshold:
            self._entries.move_to_end(best_id)
            self.hits += 1
            hit_entry = self._entries[best_id]
            return CacheLookupResult(
                response=hit_entry.response,
                cache_hit=True,
                similarity=best_sim,
                matched_namespace=namespace,
            )

        self.misses += 1
        fresh = model_fn(query)
        while len(self._entries) >= self.max_entries:
            self._entries.popitem(last=False)

        self._seq += 1
        new_id = f"e_{self._seq}"
        self._entries[new_id] = _CacheEntry(
            entry_id=new_id,
            namespace=namespace,
            query=query,
            vec=q_vec,
            response=fresh,
            created_at=now,
        )
        return CacheLookupResult(
            response=fresh,
            cache_hit=False,
            similarity=max(0.0, best_sim),
            matched_namespace=namespace,
        )
