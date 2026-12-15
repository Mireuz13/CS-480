"""#44 — Selective Long-Term Memory with Secret Filtering & Slot Superseding."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

PressureStatus = Literal["ok", "memory_pressure_warning", "flush_required"]


@dataclass(frozen=True, slots=True)
class CandidateMemory:
    """Candidate memory item extracted from a user/assistant turn."""

    memory_key: str | None
    content: str
    importance: float


@dataclass(frozen=True, slots=True)
class StoredMemory:
    """Persisted memory entry with versioning and token cost."""

    memory_id: str
    memory_key: str | None
    content: str
    importance: float
    token_count: int
    active: bool = True
    superseded_by: str | None = None


class MemoryExtractorProtocol(Protocol):
    """Protocol for offline/live candidate fact extraction from conversation turns."""

    def extract_candidates(self, turn_text: str) -> Sequence[CandidateMemory]:
        """Return zero or more CandidateMemory items parsed from ``turn_text``."""
        ...


@dataclass(frozen=True, slots=True)
class IngestionReport:
    """Summary of selective memory admission, secret blocking, and slot updates."""

    stored_ids: tuple[str, ...]
    superseded_ids: tuple[str, ...]
    skipped_low_importance: int
    blocked_secrets: int


def contains_secret_or_credential(text: str) -> bool:
    """Return True if ``text`` appears to contain an API key, token, OTP, or password."""
    raise NotImplementedError("Implement secret/credential detector for memory admission.")


def check_memgpt_pressure(
    current_tokens: int,
    context_limit_tokens: int,
    *,
    warning_ratio: float = 0.70,
    flush_ratio: float = 1.00,
) -> PressureStatus:
    """Classify window occupancy into MemGPT OS memory pressure states."""
    raise NotImplementedError("Implement MemGPT 70%/100% pressure classifier.")


class SelectiveMemoryStore:
    """Long-term memory store enforcing importance admission, secret blocking, and slot updates."""

    def __init__(self, *, min_importance: float = 0.6, chars_per_token: int = 4) -> None:
        """Initialize memory store configuration."""
        raise NotImplementedError("Initialize SelectiveMemoryStore.")

    def ingest_turn(
        self, turn_text: str, extractor: MemoryExtractorProtocol
    ) -> IngestionReport:
        """Selectively store durable non-secret memories, superseding prior matching keys."""
        raise NotImplementedError("Implement selective turn ingestion.")

    def get_active_memories(self) -> list[StoredMemory]:
        """Return currently active non-superseded memories."""
        raise NotImplementedError("Return active memories.")

    def retrieve_memories(
        self, query: str, *, max_tokens: int = 200, top_k: int = 5
    ) -> list[StoredMemory]:
        """Retrieve relevant active memories bounded strictly by max_tokens and top_k."""
        raise NotImplementedError("Implement paginated/budgeted memory retrieval.")
