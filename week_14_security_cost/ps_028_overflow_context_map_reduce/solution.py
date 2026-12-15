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


def _count_tokens(text: str) -> int:
    return len(text.split())


def chunk_with_token_budget(
    text: str,
    max_chunk_tokens: int,
    *,
    overlap_tokens: int = 8,
) -> list[str]:
    """Split text into overlapping chunks strictly bounded by max_chunk_tokens whitespace tokens."""
    if max_chunk_tokens < 1:
        raise ValueError("max_chunk_tokens must be positive")
    if overlap_tokens < 0 or overlap_tokens >= max_chunk_tokens:
        raise ValueError("overlap_tokens must satisfy 0 <= overlap_tokens < max_chunk_tokens")

    words = text.split()
    if not words:
        return []
    step = max_chunk_tokens - overlap_tokens
    chunks: list[str] = []
    pos = 0
    while pos < len(words):
        chunks.append(" ".join(words[pos : pos + max_chunk_tokens]))
        if pos + max_chunk_tokens >= len(words):
            break
        pos += step
    return chunks


def map_reduce_long_context(
    document: str,
    question: str,
    client: BoundedContextModel,
    *,
    max_context_tokens: int = 64,
    prompt_overhead_tokens: int = 16,
) -> MapReduceOutcome:
    """Process arbitrarily long context with chunked Map + recursive hierarchical tree Reduce."""
    q_words = question.split()
    fixed_cost = min(prompt_overhead_tokens, 6) + len(q_words)
    payload_budget = max_context_tokens - fixed_cost
    if payload_budget < 4:
        raise ValueError("max_context_tokens too small for question and prompt overhead")

    overlap = min(6, payload_budget // 4)
    chunks = chunk_with_token_budget(document, payload_budget, overlap_tokens=overlap)
    if not chunks:
        return MapReduceOutcome(
            final_answer="NO_FINDINGS",
            chunks_processed=0,
            map_hits=0,
            reduce_levels=0,
            max_prompt_tokens_seen=0,
        )

    max_seen = 0
    partials: list[str] = []

    def _call(stage: str, body: str) -> str:
        nonlocal max_seen
        prompt = f"{stage} Q: {question.strip()} | DATA: {body.strip()}"
        words = prompt.split()
        if len(words) > max_context_tokens:
            # Clamp overhead defensively if caller passed loose prompt_overhead_tokens
            allowed_body = max(1, max_context_tokens - len(f"{stage} Q: {question.strip()} | DATA:".split()))
            body_words = body.split()[:allowed_body]
            prompt = f"{stage} Q: {question.strip()} | DATA: {' '.join(body_words)}"
            words = prompt.split()
        max_seen = max(max_seen, len(words))
        return client.complete(prompt)

    for chunk in chunks:
        mapped = _call("MAP", chunk).strip()
        if mapped and mapped != "NO_FINDINGS":
            partials.append(mapped)

    if not partials:
        return MapReduceOutcome(
            final_answer="NO_FINDINGS",
            chunks_processed=len(chunks),
            map_hits=0,
            reduce_levels=0,
            max_prompt_tokens_seen=max_seen,
        )

    current = partials
    levels = 0
    reduce_body_budget = max(4, max_context_tokens - len(f"REDUCE Q: {question.strip()} | DATA:".split()))

    while len(current) > 1 or levels == 0:
        levels += 1
        next_level: list[str] = []
        batch: list[str] = []
        batch_tokens = 0
        for item in current:
            item_toks = _count_tokens(item)
            if item_toks > reduce_body_budget:
                item = " ".join(item.split()[:reduce_body_budget])
                item_toks = reduce_body_budget
            if batch and batch_tokens + item_toks > reduce_body_budget:
                next_level.append(_call("REDUCE", " ; ".join(batch)).strip())
                batch = [item]
                batch_tokens = item_toks
            else:
                batch.append(item)
                batch_tokens += item_toks
        if batch:
            next_level.append(_call("REDUCE", " ; ".join(batch)).strip())
        current = next_level
        if len(current) == 1:
            break

    return MapReduceOutcome(
        final_answer=current[0],
        chunks_processed=len(chunks),
        map_hits=len(partials),
        reduce_levels=levels,
        max_prompt_tokens_seen=max_seen,
    )
