"""Solución de referencia para w00_02: Streaming Perezoso de Tokens con Generadores."""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

_WORD_TOKEN_RE = re.compile(r"\S+")
_TOKEN_WITH_WS_RE = re.compile(r"\S+|\s+")


@dataclass(frozen=True, slots=True)
class TokenChunk:
    """Fragmento inmutable emitido durante un stream simulado."""

    index: int
    text: str
    is_final: bool


def stream_tokens(text: str, include_whitespace: bool = False) -> Iterator[str]:
    """Emite perezosamente tokens de `text` sin materializar una lista completa."""
    if not isinstance(text, str):
        raise TypeError(f"text must be str, got {type(text).__name__}.")

    pattern = _TOKEN_WITH_WS_RE if include_whitespace else _WORD_TOKEN_RE

    def _generator() -> Iterator[str]:
        for match in pattern.finditer(text):
            yield match.group(0)

    return _generator()


def stream_chunks(text: str, chunk_size: int = 4) -> Iterator[TokenChunk]:
    """Emite perezosamente fragmentos `TokenChunk` de longitud máxima `chunk_size`."""
    if not isinstance(text, str):
        raise TypeError(f"text must be str, got {type(text).__name__}.")
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError(f"chunk_size must be a positive integer, got {chunk_size!r}.")

    total_len = len(text)

    def _generator() -> Iterator[TokenChunk]:
        for index, start in enumerate(range(0, total_len, chunk_size)):
            end = start + chunk_size
            yield TokenChunk(
                index=index,
                text=text[start:end],
                is_final=end >= total_len,
            )

    return _generator()
