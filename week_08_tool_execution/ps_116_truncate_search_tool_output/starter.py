"""#116 — Bounded Search Tool Output with File Diversity and Omission Footer."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SearchMatch:
    """Single code/text search hit returned by grep/ripgrep-like backend."""

    file_path: str
    line_no: int
    snippet: str
    score: float = 1.0


@dataclass(frozen=True, slots=True)
class TruncatedSearchOutput:
    """Context-bounded search tool reply honoring strict character limits."""

    rendered: str
    included_count: int
    omitted_count: int
    represented_files: tuple[str, ...]
    truncated: bool


def format_bounded_search_output(
    matches: Sequence[SearchMatch],
    *,
    max_chars: int = 800,
) -> TruncatedSearchOutput:
    """Format matches round-robin across files strictly keeping len(rendered) <= max_chars."""
    raise NotImplementedError("Implement file-diverse bounded search output formatting.")
