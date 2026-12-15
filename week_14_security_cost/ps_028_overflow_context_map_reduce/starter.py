from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class MapReduceOutcome:
    """Result and execution telemetry of hierarchical context map-reduce."""

    final_answer: str
    chunks_processed: int
    map_hits: int
    reduce_levels: int
    max_prompt_tokens_seen: int


class BoundedContextModel(Protocol):
    """LLM interface enforcing hard context-window limit on every call."""

    def complete(self, prompt: str) -> str:
        """Run one completion rejecting inputs over context window."""
        ...


def chunk_with_token_budget(
    text: str,
    max_chunk_tokens: int,
    *,
    overlap_tokens: int = 8,
) -> list[str]:
    """Split text into overlapping chunks strictly bounded by max_chunk_tokens whitespace tokens."""
    raise NotImplementedError("Implement token-bounded overlapping chunker.")


def map_reduce_long_context(
    document: str,
    question: str,
    client: BoundedContextModel,
    *,
    max_context_tokens: int = 64,
    prompt_overhead_tokens: int = 16,
) -> MapReduceOutcome:
    """Process arbitrarily long context with chunked Map + recursive hierarchical tree Reduce."""
    raise NotImplementedError("Implement multi-level map-reduce staying strictly inside context budget.")
