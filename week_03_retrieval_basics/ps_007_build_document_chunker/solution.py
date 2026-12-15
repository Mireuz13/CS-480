"""Solución de referencia para #07: Build a Document Chunker."""
from __future__ import annotations

import re

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _validate_chunk_params(chunk_size: int, overlap: int) -> None:
    """Valida que `chunk_size > 0` y `0 <= overlap < chunk_size`."""
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError(f"`chunk_size` must be a positive integer, got {chunk_size!r}.")
    if isinstance(overlap, bool) or not isinstance(overlap, int) or overlap < 0:
        raise ValueError(f"`overlap` must be a non-negative integer, got {overlap!r}.")
    if overlap >= chunk_size:
        raise ValueError(
            f"`overlap` ({overlap}) must be strictly less than `chunk_size` ({chunk_size})."
        )


def _find_last_whitespace(text: str, start: int, end: int) -> int | None:
    """Retorna el índice del último carácter whitespace en `text[start:end]`, o `None`."""
    for idx in range(end - 1, start - 1, -1):
        if text[idx].isspace():
            return idx
    return None


def _find_first_whitespace(text: str, start: int, end: int) -> int | None:
    """Retorna el índice del primer carácter whitespace en `text[start:end]`, o `None`."""
    for idx in range(start, end):
        if text[idx].isspace():
            return idx
    return None


def _compute_next_word_start(
    text: str,
    start: int,
    end: int,
    overlap: int,
) -> int:
    """Calcula el siguiente cursor de inicio alineado a palabra con progreso estricto."""
    if overlap == 0:
        return end

    candidate = max(start + 1, end - overlap)
    if candidate >= end:
        return end

    # Si `candidate` ya cae justo al inicio de una palabra, se conserva tal cual.
    if text[candidate - 1].isspace() and not text[candidate].isspace():
        return candidate

    # Si cae en espacios o dentro de una palabra, avanza al inicio de la siguiente palabra.
    ws_forward = _find_first_whitespace(text, candidate, end)
    if ws_forward is not None:
        pos = ws_forward + 1
        while pos < end and text[pos].isspace():
            pos += 1
        if pos < end:
            return pos

    # Si todo el chunk `[start:end]` es una única palabra/URL continua, desliza por `end - overlap`.
    if _find_last_whitespace(text, start, end) is None:
        return candidate

    # Si la última palabra del chunk excede `overlap`, avanza limpio al final del chunk.
    return end


def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50,
    *,
    respect_word_boundary: bool = True,
) -> list[str]:
    """Divide `text` en chunks acotados por `chunk_size` con solapamiento `overlap`."""
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a str, got {type(text).__name__}.")
    _validate_chunk_params(chunk_size, overlap)

    if not text.strip():
        return []

    n = len(text)
    if not respect_word_boundary:
        step = chunk_size - overlap
        chunks_hard: list[str] = []
        start = 0
        while start < n:
            end = min(start + chunk_size, n)
            chunks_hard.append(text[start:end])
            if end >= n:
                break
            start += step
        return chunks_hard

    chunks: list[str] = []
    start = 0
    prev_end = -1

    while start < n:
        while start < n and text[start].isspace():
            start += 1
        if start >= n:
            break

        raw_end = min(start + chunk_size, n)
        end = raw_end

        if raw_end < n and not text[raw_end].isspace() and not text[raw_end - 1].isspace():
            ws_back = _find_last_whitespace(text, start, raw_end)
            if ws_back is not None and ws_back > start:
                end = ws_back

        while end > start and text[end - 1].isspace():
            end -= 1

        # Evita emitir un sub-chunk estrictamente contenido en el chunk previo.
        if end <= prev_end:
            start = prev_end
            continue

        chunks.append(text[start:end])
        prev_end = end

        if raw_end >= n or end >= n:
            break

        next_start = _compute_next_word_start(text, start=start, end=end, overlap=overlap)
        start = max(start + 1, next_start)

    return chunks


def split_sentences(text: str) -> list[str]:
    """Separa `text` en oraciones completas preservando la puntuación final."""
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a str, got {type(text).__name__}.")
    stripped = text.strip()
    if not stripped:
        return []
    return [part.strip() for part in _SENTENCE_SPLIT_RE.split(stripped) if part.strip()]


def chunk_by_sentences(
    text: str,
    max_chars: int = 500,
    overlap_sentences: int = 1,
) -> list[str]:
    """Agrupa oraciones consecutivas en chunks de hasta `max_chars` caracteres."""
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a str, got {type(text).__name__}.")
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or max_chars <= 0:
        raise ValueError(f"`max_chars` must be a positive integer, got {max_chars!r}.")
    if (
        isinstance(overlap_sentences, bool)
        or not isinstance(overlap_sentences, int)
        or overlap_sentences < 0
    ):
        raise ValueError(
            f"`overlap_sentences` must be a non-negative integer, got {overlap_sentences!r}."
        )

    sentences = split_sentences(text)
    if not sentences:
        return []

    chunks: list[str] = []
    idx = 0
    total = len(sentences)

    while idx < total:
        current = sentences[idx]
        if len(current) > max_chars:
            chunks.extend(
                chunk_text(current, chunk_size=max_chars, overlap=0, respect_word_boundary=True)
            )
            idx += 1
            continue

        packed = [current]
        current_len = len(current)
        end_idx = idx + 1

        while end_idx < total:
            candidate = sentences[end_idx]
            projected_len = current_len + 1 + len(candidate)
            if projected_len > max_chars:
                break
            packed.append(candidate)
            current_len = projected_len
            end_idx += 1

        chunks.append(" ".join(packed))
        if end_idx >= total:
            break

        next_idx = max(idx + 1, end_idx - overlap_sentences)
        idx = next_idx

    return chunks
