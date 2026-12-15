"""Solución de referencia para py_06: Pipelines de Streaming con Generadores O(1)."""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator
from itertools import islice
from typing import TypeVar

T = TypeVar("T")


def iter_chunks(text: str, chunk_size: int) -> Iterator[str]:
    """Divide `text` en fragmentos perezosos de longitud máxima `chunk_size`."""
    if not isinstance(text, str):
        raise TypeError(f"text must be str, got {type(text).__name__}.")
    if chunk_size <= 0:
        raise ValueError("chunk_size must be > 0.")

    def _chunk_generator() -> Iterator[str]:
        for start in range(0, len(text), chunk_size):
            yield text[start : start + chunk_size]

    return _chunk_generator()


def filter_non_empty(lines: Iterable[str], *, strip: bool = True) -> Iterator[str]:
    """Emite perezosamente las líneas no vacías (opcionalmente aplicando `.strip()`)."""
    for line in lines:
        candidate = line.strip() if strip else line
        if candidate:
            yield candidate


def batch_stream(items: Iterable[T], batch_size: int) -> Iterator[tuple[T, ...]]:
    """Agrupa `items` en tuplas de tamaño `batch_size` usando `itertools.islice`."""
    if batch_size <= 0:
        raise ValueError("batch_size must be > 0.")

    def _batch_generator() -> Iterator[tuple[T, ...]]:
        iterator = iter(items)
        while batch := tuple(islice(iterator, batch_size)):
            yield batch

    return _batch_generator()


def take_n(items: Iterable[T], n: int) -> Iterator[T]:
    """Emite a lo sumo `n` elementos de `items` usando `itertools.islice`."""
    if n < 0:
        raise ValueError("n must be >= 0.")

    def _take_generator() -> Iterator[T]:
        yield from islice(items, n)

    return _take_generator()


def _count_line_words(line: str) -> Iterator[tuple[str, int]]:
    counts = Counter(line.split())
    yield from counts.items()


def stream_word_counts(lines: Iterable[str]) -> Iterator[tuple[str, int]]:
    """Emite pares `(palabra, conteo)` por línea delegando con `yield from`."""
    for line in lines:
        yield from _count_line_words(line)


def run_streaming_pipeline(
    lines: Iterable[str],
    *,
    batch_size: int = 4,
    limit: int | None = None,
) -> Iterator[tuple[tuple[str, int], ...]]:
    """Encadena `filter_non_empty -> stream_word_counts -> batch_stream (-> take_n)`."""
    if batch_size <= 0:
        raise ValueError("batch_size must be > 0.")
    if limit is not None and limit < 0:
        raise ValueError("limit must be >= 0 when provided.")

    non_empty = filter_non_empty(lines, strip=True)
    word_counts = stream_word_counts(non_empty)
    batched = batch_stream(word_counts, batch_size=batch_size)
    if limit is not None:
        return take_n(batched, limit)
    return batched
