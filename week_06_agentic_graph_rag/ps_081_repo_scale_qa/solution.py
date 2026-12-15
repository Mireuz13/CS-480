"""#81 — Repo-Scale QA via Structural Map and Budgeted File Slices solution."""

from __future__ import annotations

import ast
import posixpath
from collections.abc import Sequence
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
        slices_by_path: dict[str, str],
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
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return ()
    symbols: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            symbols.append(node.name)
    return tuple(symbols)


def is_safe_repo_relpath(rel_path: str) -> bool:
    """Validate normalized POSIX-like relative path (reject '..' traversal and leading '/')."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        return False
    raw = rel_path.strip().replace("\\", "/")
    if raw.startswith("/") or "\x00" in raw:
        return False
    # Drive letter guard (Windows)
    if len(raw) >= 2 and raw[1] == ":":
        return False
    parts = [p for p in raw.split("/") if p]
    if not parts or any(p == ".." for p in parts):
        return False
    normalized = posixpath.normpath(raw)
    if normalized in (".", "..") or normalized.startswith("../") or normalized.startswith("/"):
        return False
    return True


def build_repo_map(files: Sequence[RepoFileEntry]) -> list[RepoSymbolSummary]:
    """Create compact deterministic RepoSymbolSummary entries sorted by rel_path."""
    summaries: list[RepoSymbolSummary] = []
    for f in files:
        if not is_safe_repo_relpath(f.rel_path):
            continue
        clean_path = posixpath.normpath(f.rel_path.strip().replace("\\", "/"))
        lines = f.content.splitlines()
        symbols = extract_python_symbols(f.content) if clean_path.endswith(".py") else ()
        summaries.append(
            RepoSymbolSummary(
                rel_path=clean_path,
                line_count=len(lines),
                symbols=symbols,
            )
        )
    summaries.sort(key=lambda s: s.rel_path)
    return summaries


def _slice_content(content: str, start_line: int | None, end_line: int | None) -> str:
    if start_line is None and end_line is None:
        return content
    lines = content.splitlines()
    s = max(1, start_line) if start_line is not None else 1
    e = min(len(lines), end_line) if end_line is not None else len(lines)
    if s > e:
        return ""
    return "\n".join(lines[s - 1 : e])


def answer_repo_question(
    question: str,
    files: Sequence[RepoFileEntry],
    navigator: RepoNavigatorProtocol,
    *,
    max_context_chars: int = 2000,
) -> RepoQAResult:
    """Navigate repo map, safely read budgeted slices, and validate file citations."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must not be empty")
    if isinstance(max_context_chars, bool) or max_context_chars <= 0:
        raise ValueError("max_context_chars must be positive int")

    cleaned_q = question.strip()
    by_path: dict[str, str] = {}
    for f in files:
        if is_safe_repo_relpath(f.rel_path):
            by_path[posixpath.normpath(f.rel_path.strip().replace("\\", "/"))] = f.content

    repo_map = build_repo_map(files)
    requests = navigator.select_files(cleaned_q, repo_map)

    slices_by_path: dict[str, str] = {}
    blocked: list[str] = []
    read_paths: list[str] = []
    chars_used = 0
    truncated = False

    for req in requests:
        if not is_safe_repo_relpath(req.rel_path):
            blocked.append(req.rel_path)
            continue
        norm_p = posixpath.normpath(req.rel_path.strip().replace("\\", "/"))
        if norm_p not in by_path:
            blocked.append(req.rel_path)
            continue

        snippet = _slice_content(by_path[norm_p], req.start_line, req.end_line)
        remaining = max_context_chars - chars_used
        if remaining <= 0:
            truncated = True
            break
        if len(snippet) > remaining:
            snippet = snippet[:remaining]
            truncated = True

        if norm_p in slices_by_path:
            slices_by_path[norm_p] += "\n" + snippet
        else:
            slices_by_path[norm_p] = snippet
            read_paths.append(norm_p)
        chars_used += len(snippet)

    if not slices_by_path:
        return RepoQAResult(
            question=cleaned_q,
            answer="No fue posible leer archivos válidos del repositorio dentro de la ruta permitida.",
            read_paths=(),
            cited_paths=(),
            blocked_paths=tuple(blocked),
            total_chars_read=0,
            truncated=truncated,
        )

    draft = navigator.answer_from_slices(cleaned_q, slices_by_path)
    valid_cited = tuple(
        p
        for p in dict.fromkeys(draft.cited_paths)
        if posixpath.normpath(p.strip().replace("\\", "/")) in slices_by_path
    )
    if not valid_cited:
        return RepoQAResult(
            question=cleaned_q,
            answer="Respuesta bloqueada por falta de citas hacia los archivos inspeccionados.",
            read_paths=tuple(read_paths),
            cited_paths=(),
            blocked_paths=tuple(blocked),
            total_chars_read=chars_used,
            truncated=truncated,
        )

    return RepoQAResult(
        question=cleaned_q,
        answer=draft.answer.strip(),
        read_paths=tuple(read_paths),
        cited_paths=valid_cited,
        blocked_paths=tuple(blocked),
        total_chars_read=chars_used,
        truncated=truncated,
    )
