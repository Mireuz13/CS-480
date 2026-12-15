from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class CacheLookupResult:
    """Result returned by SemanticResponseCache.lookup_or_generate."""

    response: str
    cache_hit: bool
    similarity: float
    matched_namespace: str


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
        self.embedder = embedder
        self.similarity_threshold = similarity_threshold
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self.hits = 0
        self.misses = 0

    def lookup_or_generate(
        self,
        query: str,
        namespace: str,
        model_fn: Callable[[str], str],
        *,
        now: float = 0.0,
    ) -> CacheLookupResult:
        """Return cached response on namespace-isolated semantic hit, or compute & store on miss."""
        raise NotImplementedError("Implement namespace-isolated TTL + LRU semantic response cache.")
