"""#81 — Repo-Scale QA via Structural Map and Budgeted File Slices."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RepoFileEntry:
    """In-memory or scanned source file inside the repository."""

    rel_path: str
    content: str


@dataclass(frozen=True, slots=True)
class RepoSymbolSummary:
    """Compact structural entry representing one file in the lightweight repo map."""

    rel_path: str
    line_count: int
    symbols: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class FileReadRequest:
    """Targeted file or line-range read request emitted by the repo navigator."""

    rel_path: str
    start_line: int | None = None
    end_line: int | None = None


@dataclass(frozen=True, slots=True)
class RepoDraftAnswer:
    """Grounded repository answer referencing read files."""

    answer: str
    cited_paths: tuple[str, ...]


class RepoNavigatorProtocol(Protocol):
    """Protocol for offline/live repository file selection and answer synthesis."""

    def select_files(
        self,
        question: str,
        repo_map: Sequence[RepoSymbolSummary],
    ) -> Sequence[FileReadRequest]:
        """Choose targeted files/line ranges to inspect given only the lightweight repo map."""
        ...

    def answer_from_slices(
        self,
        question: str,
        slices_by_path: Mapping[str, str],
    ) -> RepoDraftAnswer:
        """Produce an answer citing inspected repository paths."""
        ...


@dataclass(frozen=True, slots=True)
class RepoQAResult:
    """Audit result of budgeted repo-scale question answering."""

    question: str
    answer: str
    read_paths: tuple[str, ...]
    cited_paths: tuple[str, ...]
    blocked_paths: tuple[str, ...]
    total_chars_read: int
    truncated: bool


def extract_python_symbols(content: str) -> tuple[str, ...]:
    """Extract top-level def/class names from Python source cleanly."""
    raise NotImplementedError("Implement lightweight AST/regex symbol extractor.")


def build_repo_map(files: Sequence[RepoFileEntry]) -> list[RepoSymbolSummary]:
    """Create compact deterministic RepoSymbolSummary entries sorted by rel_path."""
    raise NotImplementedError("Implement lightweight repo skeleton map.")


def is_safe_repo_relpath(rel_path: str) -> bool:
    """Validate normalized POSIX-like relative path (reject '..' traversal and leading '/')."""
    raise NotImplementedError("Implement path traversal guard.")


def answer_repo_question(
    question: str,
    files: Sequence[RepoFileEntry],
    navigator: RepoNavigatorProtocol,
    *,
    max_context_chars: int = 2000,
) -> RepoQAResult:
    """Navigate repo map, safely read budgeted slices, and validate file citations."""
    raise NotImplementedError("Implement repo-scale QA engine.")
