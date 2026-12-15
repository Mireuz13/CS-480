"""#07: Build a Document Chunker (ps_007_build_document_chunker).

Semana: week_03_retrieval_basics
Modo: implement | Stack: stdlib | Dificultad: easy

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_03_retrieval_basics/ps_007_build_document_chunker/test_solution.py -v
"""
from __future__ import annotations


def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50,
    *,
    respect_word_boundary: bool = True,
) -> list[str]:
    """Divide `text` en fragmentos de tamaño máximo `chunk_size` con solapamiento `overlap`.

    Reglas:
    - Valida `chunk_size > 0` y `0 <= overlap < chunk_size` (lanza `ValueError`).
    - Si `text` está vacío o solo contiene espacios en blanco, retorna `[]`.
    - Con `respect_word_boundary=True`: evita partir palabras cuando existen espacios en
      la ventana, haciendo *fallback* al corte duro si una palabra/URL excede `chunk_size`,
      y garantiza progreso estricto del cursor (sin bucles infinitos ni sub-chunks redundantes).
    - Con `respect_word_boundary=False`: aplica ventana deslizante exacta de paso `chunk_size - overlap`.

    Ejemplo:
        >>> chunk_text("abcdefghij", chunk_size=4, overlap=1, respect_word_boundary=False)
        ['abcd', 'defg', 'ghij']

    Raises:
        TypeError: Si `text` no es `str`.
        ValueError: Si `chunk_size <= 0` o `not (0 <= overlap < chunk_size)`.
    """
    raise NotImplementedError("TODO: Implementa chunk_text en starter.py")


def split_sentences(text: str) -> list[str]:
    """Separa `text` en oraciones completas preservando la puntuación final.

    No debe romper números decimales (`3.14`) ni URLs/dominios (`api.example.com`).

    Raises:
        TypeError: Si `text` no es `str`.
    """
    raise NotImplementedError("TODO: Implementa split_sentences en starter.py")


def chunk_by_sentences(
    text: str,
    max_chars: int = 500,
    overlap_sentences: int = 1,
) -> list[str]:
    """Agrupa oraciones en chunks de hasta `max_chars` caracteres con solapamiento de oraciones.

    Reglas:
    - Valida `max_chars > 0` y `overlap_sentences >= 0` (`ValueError`).
    - Cada chunk debe cumplir `len(chunk) <= max_chars`; si una sola oración supera
      `max_chars`, se subdivide con `chunk_text(sentence, chunk_size=max_chars, overlap=0)`.
    - El avance del índice debe ser estrictamente positivo (`next_idx >= idx + 1`) incluso
      si `overlap_sentences` supera la cantidad de oraciones del chunk actual.

    Raises:
        TypeError: Si `text` no es `str`.
        ValueError: Si `max_chars <= 0` o `overlap_sentences < 0`.
    """
    raise NotImplementedError("TODO: Implementa chunk_by_sentences en starter.py")
