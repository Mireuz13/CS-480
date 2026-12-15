"""#44 — Selective Long-Term Memory reference solution."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Literal, Protocol

PressureStatus = Literal["ok", "memory_pressure_warning", "flush_required"]

_API_TOKEN_RE = re.compile(r"\b(?:sk|pk|rk|ghp|xoxb)-[A-Za-z0-9_\-]{6,}\b", re.I)
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._\-+/=]{6,}", re.I)
_SECRET_PHRASE_RE = re.compile(
    r"\b(?:password|contraseña|api\s*key|secret\s*key|otp|pin)\b\s*(?:is|es|:|=)\s*\S+",
    re.I,
)
_WORD_RE = re.compile(r"[a-z0-9áéíóúñ]+")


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
    return bool(
        _API_TOKEN_RE.search(text)
        or _BEARER_RE.search(text)
        or _SECRET_PHRASE_RE.search(text)
    )


def check_memgpt_pressure(
    current_tokens: int,
    context_limit_tokens: int,
    *,
    warning_ratio: float = 0.70,
    flush_ratio: float = 1.00,
) -> PressureStatus:
    """Classify window occupancy into MemGPT OS memory pressure states."""
    if isinstance(current_tokens, bool) or current_tokens < 0:
        raise ValueError("current_tokens must be non-negative int")
    if isinstance(context_limit_tokens, bool) or context_limit_tokens <= 0:
        raise ValueError("context_limit_tokens must be positive int")
    if not (0.0 < warning_ratio <= flush_ratio):
        raise ValueError("Require 0 < warning_ratio <= flush_ratio")

    ratio = current_tokens / context_limit_tokens
    if ratio >= flush_ratio:
        return "flush_required"
    if ratio >= warning_ratio:
        return "memory_pressure_warning"
    return "ok"


class SelectiveMemoryStore:
    """Long-term memory store enforcing importance admission, secret blocking, and slot updates."""

    def __init__(self, *, min_importance: float = 0.6, chars_per_token: int = 4) -> None:
        if isinstance(min_importance, bool) or not (0.0 <= min_importance <= 1.0):
            raise ValueError("min_importance must be in [0.0, 1.0]")
        if isinstance(chars_per_token, bool) or chars_per_token <= 0:
            raise ValueError("chars_per_token must be positive int")
        self.min_importance = float(min_importance)
        self.chars_per_token = chars_per_token
        self._records: list[StoredMemory] = []

    def ingest_turn(
        self, turn_text: str, extractor: MemoryExtractorProtocol
    ) -> IngestionReport:
        """Selectively store durable non-secret memories, superseding prior matching keys."""
        if not isinstance(turn_text, str) or not turn_text.strip():
            raise ValueError("turn_text must not be empty")

        stored_ids: list[str] = []
        superseded_ids: list[str] = []
        skipped_low = 0
        blocked_sec = 0

        for cand in extractor.extract_candidates(turn_text.strip()):
            text = cand.content.strip()
            if not text:
                skipped_low += 1
                continue
            if contains_secret_or_credential(text):
                blocked_sec += 1
                continue
            if cand.importance < self.min_importance:
                skipped_low += 1
                continue

            new_id = f"mem_{len(self._records) + 1}"
            toks = max(1, math.ceil(len(text) / self.chars_per_token))
            norm_key = cand.memory_key.strip().lower() if cand.memory_key and cand.memory_key.strip() else None

            if norm_key is not None:
                for idx, existing in enumerate(self._records):
                    if existing.active and existing.memory_key == norm_key:
                        self._records[idx] = replace(
                            existing, active=False, superseded_by=new_id
                        )
                        superseded_ids.append(existing.memory_id)

            self._records.append(
                StoredMemory(
                    memory_id=new_id,
                    memory_key=norm_key,
                    content=text,
                    importance=float(cand.importance),
                    token_count=toks,
                    active=True,
                    superseded_by=None,
                )
            )
            stored_ids.append(new_id)

        return IngestionReport(
            stored_ids=tuple(stored_ids),
            superseded_ids=tuple(superseded_ids),
            skipped_low_importance=skipped_low,
            blocked_secrets=blocked_sec,
        )

    def get_active_memories(self) -> list[StoredMemory]:
        """Return currently active non-superseded memories."""
        return [m for m in self._records if m.active]

    def retrieve_memories(
        self, query: str, *, max_tokens: int = 200, top_k: int = 5
    ) -> list[StoredMemory]:
        """Retrieve relevant active memories bounded strictly by max_tokens and top_k."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must not be empty")
        if isinstance(max_tokens, bool) or max_tokens <= 0:
            raise ValueError("max_tokens must be positive int")
        if isinstance(top_k, bool) or top_k < 0:
            raise ValueError("top_k must be non-negative int")
        if top_k == 0:
            return []

        q_toks = set(_WORD_RE.findall(query.lower()))
        active = self.get_active_memories()
        if not active:
            return []

        def _score(mem: StoredMemory) -> float:
            m_toks = set(_WORD_RE.findall(mem.content.lower()))
            key_toks = set(_WORD_RE.findall(mem.memory_key or ""))
            overlap = len(q_toks & (m_toks | key_toks)) / len(q_toks) if q_toks else 0.0
            return overlap + 0.25 * mem.importance

        ranked = sorted(active, key=lambda m: (-_score(m), -m.importance, m.memory_id))
        picked: list[StoredMemory] = []
        used = 0
        for mem in ranked:
            if len(picked) >= top_k:
                break
            if used + mem.token_count > max_tokens:
                continue
            picked.append(mem)
            used += mem.token_count
        return picked
