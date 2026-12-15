"""#116 — Bounded Search Tool Output reference solution."""

from __future__ import annotations

from collections import OrderedDict, deque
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


def _format_line(m: SearchMatch) -> str:
    clean_snip = " ".join(m.snippet.splitlines()).strip()
    return f"{m.file_path}:{m.line_no}: {clean_snip}"


def _build_round_robin_stream(matches: Sequence[SearchMatch]) -> list[SearchMatch]:
    by_file: OrderedDict[str, list[SearchMatch]] = OrderedDict()
    for m in matches:
        by_file.setdefault(m.file_path, []).append(m)

    queues: list[tuple[float, str, deque[SearchMatch]]] = []
    for fpath, group in by_file.items():
        ordered_group = sorted(group, key=lambda m: (-m.score, m.line_no))
        top_score = ordered_group[0].score
        queues.append((top_score, fpath, deque(ordered_group)))
    queues.sort(key=lambda item: (-item[0], item[1]))

    stream: list[SearchMatch] = []
    active = [q for _, _, q in queues]
    while active:
        next_active: list[deque[SearchMatch]] = []
        for q in active:
            if q:
                stream.append(q.popleft())
            if q:
                next_active.append(q)
        active = next_active
    return stream


def _truncation_footer(omitted_count: int, total_files: int) -> str:
    return f"... [truncated: omitted {omitted_count} matches across {total_files} files; refine query]"


def format_bounded_search_output(
    matches: Sequence[SearchMatch],
    *,
    max_chars: int = 800,
) -> TruncatedSearchOutput:
    """Format matches round-robin across files strictly keeping len(rendered) <= max_chars."""
    if isinstance(max_chars, bool) or max_chars <= 0:
        raise ValueError("max_chars must be a positive integer")
    if not matches:
        empty_msg = "No matches found."
        return TruncatedSearchOutput(
            rendered=empty_msg[:max_chars],
            included_count=0,
            omitted_count=0,
            represented_files=(),
            truncated=False,
        )

    stream = _build_round_robin_stream(matches)
    total_files = len({m.file_path for m in stream})
    all_lines = [_format_line(m) for m in stream]
    full_joined = "\n".join(all_lines)

    if len(full_joined) <= max_chars:
        rep_files = tuple(dict.fromkeys(m.file_path for m in stream))
        return TruncatedSearchOutput(
            rendered=full_joined,
            included_count=len(stream),
            omitted_count=0,
            represented_files=rep_files,
            truncated=False,
        )

    # Greedily add complete lines leaving room for exact omission footer.
    included: list[SearchMatch] = []
    included_lines: list[str] = []

    for idx, (match, line) in enumerate(zip(stream, all_lines, strict=True)):
        candidate_lines = included_lines + [line]
        remaining = len(stream) - (idx + 1)
        if remaining == 0:
            candidate_text = "\n".join(candidate_lines)
        else:
            footer = _truncation_footer(remaining, total_files)
            candidate_text = "\n".join(candidate_lines) + "\n" + footer

        if len(candidate_text) <= max_chars:
            included.append(match)
            included_lines.append(line)
        else:
            break

    # Edge case: even the very first line + footer exceeded max_chars (e.g. minified bundle line).
    if not included_lines:
        omitted = max(0, len(stream) - 1)
        footer = f"... [truncated {omitted}]"
        if max_chars <= len(footer):
            rendered = ("... [truncated]")[:max_chars]
            return TruncatedSearchOutput(
                rendered=rendered,
                included_count=0,
                omitted_count=len(stream),
                represented_files=(),
                truncated=True,
            )
        avail = max_chars - len(footer) - 1
        clipped_line = all_lines[0][: max(0, avail)]
        rendered = (f"{clipped_line}\n{footer}" if clipped_line else footer)[:max_chars]
        return TruncatedSearchOutput(
            rendered=rendered,
            included_count=1 if clipped_line else 0,
            omitted_count=len(stream) - (1 if clipped_line else 0),
            represented_files=(stream[0].file_path,) if clipped_line else (),
            truncated=True,
        )

    omitted_count = len(stream) - len(included)
    final_footer = _truncation_footer(omitted_count, total_files)
    rendered = ("\n".join(included_lines) + "\n" + final_footer)[:max_chars]
    rep_files = tuple(dict.fromkeys(m.file_path for m in included))
    return TruncatedSearchOutput(
        rendered=rendered,
        included_count=len(included),
        omitted_count=omitted_count,
        represented_files=rep_files,
        truncated=True,
    )
