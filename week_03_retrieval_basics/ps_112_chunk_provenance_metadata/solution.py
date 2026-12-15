"""Solución de referencia para #112: Tell Each Chunk Where It Came From."""
from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass

_ATX_HEADING_RE = re.compile(r"^[ \t]{0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")


@dataclass(frozen=True, slots=True)
class ChunkProvenance:
    """Metadatos forenses de procedencia para un chunk extraído de `raw_text`."""

    doc_id: str
    chunk_index: int
    char_start: int
    char_end: int
    source_path: str
    section_title: str | None = None


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    """Fragmento de documento acompañado de su procedencia exacta."""

    text: str
    provenance: ChunkProvenance


def extract_markdown_sections(raw_text: str) -> list[tuple[int, str]]:
    """Extrae `(char_offset, section_title)` de encabezados Markdown ATX fuera de código."""
    if not isinstance(raw_text, str):
        raise TypeError(f"`raw_text` must be a str, got {type(raw_text).__name__}.")

    sections: list[tuple[int, str]] = []
    offset = 0
    active_fence: str | None = None

    for line in raw_text.splitlines(keepends=True):
        stripped_line = line.rstrip("\r\n")
        fence_match = _FENCE_RE.match(stripped_line)
        if fence_match:
            fence_token = fence_match.group(1)
            if active_fence is None:
                active_fence = fence_token[0]
            elif fence_token[0] == active_fence:
                active_fence = None
        elif active_fence is None:
            heading_match = _ATX_HEADING_RE.match(stripped_line)
            if heading_match:
                title = heading_match.group(2).strip()
                if title:
                    sections.append((offset, title))
        offset += len(line)

    return sections


def _find_last_ws(text: str, start: int, end: int) -> int | None:
    for idx in range(end - 1, start - 1, -1):
        if text[idx].isspace():
            return idx
    return None


def _find_first_ws(text: str, start: int, end: int) -> int | None:
    for idx in range(start, end):
        if text[idx].isspace():
            return idx
    return None


def _next_word_cursor(text: str, start: int, end: int, overlap: int) -> int:
    if overlap == 0:
        return end

    candidate = max(start + 1, end - overlap)
    if candidate >= end:
        return end
    if text[candidate - 1].isspace() and not text[candidate].isspace():
        return candidate

    ws_forward = _find_first_ws(text, candidate, end)
    if ws_forward is not None:
        pos = ws_forward + 1
        while pos < end and text[pos].isspace():
            pos += 1
        if pos < end:
            return pos

    if _find_last_ws(text, start, end) is None:
        return candidate
    return end


def _active_section_at(
    section_offsets: list[int],
    section_titles: list[str],
    char_pos: int,
) -> str | None:
    if not section_offsets:
        return None
    idx = bisect_right(section_offsets, char_pos)
    return section_titles[idx - 1] if idx > 0 else None


def chunk_with_provenance(
    raw_text: str,
    doc_id: str,
    source_path: str,
    *,
    chunk_size: int = 500,
    overlap: int = 50,
    respect_word_boundary: bool = True,
) -> list[DocumentChunk]:
    """Trocea `raw_text` preservando offsets exactos `[char_start:char_end]` y sección."""
    if not isinstance(raw_text, str):
        raise TypeError(f"`raw_text` must be a str, got {type(raw_text).__name__}.")
    if not isinstance(doc_id, str):
        raise TypeError(f"`doc_id` must be a str, got {type(doc_id).__name__}.")
    if not isinstance(source_path, str):
        raise TypeError(f"`source_path` must be a str, got {type(source_path).__name__}.")
    if not doc_id.strip():
        raise ValueError("`doc_id` must be a non-empty string.")
    if not source_path.strip():
        raise ValueError("`source_path` must be a non-empty string.")
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError(f"`chunk_size` must be a positive integer, got {chunk_size!r}.")
    if isinstance(overlap, bool) or not isinstance(overlap, int) or overlap < 0:
        raise ValueError(f"`overlap` must be a non-negative integer, got {overlap!r}.")
    if overlap >= chunk_size:
        raise ValueError(
            f"`overlap` ({overlap}) must be strictly less than `chunk_size` ({chunk_size})."
        )

    if not raw_text.strip():
        return []

    sections = extract_markdown_sections(raw_text)
    section_offsets = [pos for pos, _ in sections]
    section_titles = [title for _, title in sections]

    spans: list[tuple[int, int]] = []
    n = len(raw_text)

    if not respect_word_boundary:
        step = chunk_size - overlap
        start = 0
        while start < n:
            end = min(start + chunk_size, n)
            spans.append((start, end))
            if end >= n:
                break
            start += step
    else:
        start = 0
        prev_end = -1
        while start < n:
            while start < n and raw_text[start].isspace():
                start += 1
            if start >= n:
                break

            raw_end = min(start + chunk_size, n)
            end = raw_end
            if (
                raw_end < n
                and not raw_text[raw_end].isspace()
                and not raw_text[raw_end - 1].isspace()
            ):
                ws_back = _find_last_ws(raw_text, start, raw_end)
                if ws_back is not None and ws_back > start:
                    end = ws_back

            while end > start and raw_text[end - 1].isspace():
                end -= 1

            if end <= prev_end:
                start = prev_end
                continue

            spans.append((start, end))
            prev_end = end
            if raw_end >= n or end >= n:
                break

            next_start = _next_word_cursor(raw_text, start=start, end=end, overlap=overlap)
            start = max(start + 1, next_start)

    result: list[DocumentChunk] = []
    for chunk_index, (char_start, char_end) in enumerate(spans):
        chunk_str = raw_text[char_start:char_end]
        provenance = ChunkProvenance(
            doc_id=doc_id,
            chunk_index=chunk_index,
            char_start=char_start,
            char_end=char_end,
            source_path=source_path,
            section_title=_active_section_at(section_offsets, section_titles, char_start),
        )
        result.append(DocumentChunk(text=chunk_str, provenance=provenance))

    return result


def verify_provenance(raw_text: str, chunks: Sequence[DocumentChunk]) -> bool:
    """Valida todos los invariantes de offsets y secuencia de `chunks` sobre `raw_text`."""
    if not isinstance(raw_text, str):
        return False

    prev_start = -1
    text_len = len(raw_text)
    for expected_idx, chunk in enumerate(chunks):
        prov = chunk.provenance
        if prov.chunk_index != expected_idx:
            return False
        if prov.char_start < 0 or prov.char_end > text_len or prov.char_start >= prov.char_end:
            return False
        if prov.char_start <= prev_start:
            return False
        if raw_text[prov.char_start : prov.char_end] != chunk.text:
            return False
        prev_start = prov.char_start
    return True
