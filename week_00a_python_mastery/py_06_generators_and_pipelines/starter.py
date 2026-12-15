"""py_06: Pipelines de Streaming con Generadores O(1) (py_06_generators_and_pipelines).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa las funciones de streaming respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_06_generators_and_pipelines/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import TypeVar

T = TypeVar("T")


def iter_chunks(text: str, chunk_size: int) -> Iterator[str]:
    """Divide `text` en fragmentos perezosos de longitud máxima `chunk_size`.

    Raises:
        TypeError: Si `text` no es `str`.
        ValueError: Si `chunk_size <= 0`.
    """
    raise NotImplementedError("TODO: Implementa iter_chunks en starter.py")


def filter_non_empty(lines: Iterable[str], *, strip: bool = True) -> Iterator[str]:
    """Emite perezosamente las líneas no vacías (opcionalmente aplicando `.strip()`)."""
    raise NotImplementedError("TODO: Implementa filter_non_empty en starter.py")


def batch_stream(items: Iterable[T], batch_size: int) -> Iterator[tuple[T, ...]]:
    """Agrupa `items` en tuplas de tamaño `batch_size` usando `itertools.islice`.

    Raises:
        ValueError: Si `batch_size <= 0`.
    """
    raise NotImplementedError("TODO: Implementa batch_stream en starter.py")


def take_n(items: Iterable[T], n: int) -> Iterator[T]:
    """Emite a lo sumo `n` elementos de `items` usando `itertools.islice`.

    Raises:
        ValueError: Si `n < 0`.
    """
    raise NotImplementedError("TODO: Implementa take_n en starter.py")


def stream_word_counts(lines: Iterable[str]) -> Iterator[tuple[str, int]]:
    """Emite pares `(palabra, conteo)` por línea delegando con `yield from`."""
    raise NotImplementedError("TODO: Implementa stream_word_counts en starter.py")


def run_streaming_pipeline(
    lines: Iterable[str],
    *,
    batch_size: int = 4,
    limit: int | None = None,
) -> Iterator[tuple[tuple[str, int], ...]]:
    """Encadena `filter_non_empty -> stream_word_counts -> batch_stream (-> take_n)`.

    Raises:
        ValueError: Si `batch_size <= 0` o `limit < 0`.
    """
    raise NotImplementedError("TODO: Implementa run_streaming_pipeline en starter.py")
