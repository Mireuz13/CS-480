"""#112: Tell Each Chunk Where It Came From (ps_112_chunk_provenance_metadata).

Semana: week_03_retrieval_basics
Modo: implement | Stack: stdlib | Dificultad: medium

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_03_retrieval_basics/ps_112_chunk_provenance_metadata/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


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
    """Extrae `(char_offset, section_title)` de encabezados Markdown ATX (`#`..`######`).

    Reglas:
    - Ignora líneas `# ...` dentro de bloques de código cercados (```` ``` ```` o `~~~`).
    - Retorna la lista ordenada por `char_offset` ascendente.

    Raises:
        TypeError: Si `raw_text` no es `str`.
    """
    raise NotImplementedError("TODO: Implementa extract_markdown_sections en starter.py")


def chunk_with_provenance(
    raw_text: str,
    doc_id: str,
    source_path: str,
    *,
    chunk_size: int = 500,
    overlap: int = 50,
    respect_word_boundary: bool = True,
) -> list[DocumentChunk]:
    """Trocea `raw_text` rastreando offsets reales y sección activa para cada chunk.

    Invariante crítica:
        Para todo `chunk` devuelto:
        `raw_text[chunk.provenance.char_start : chunk.provenance.char_end] == chunk.text`

    No debe normalizar espacios internos ni usar `raw_text.find(...)` (que falla
    en párrafos repetidos).

    Raises:
        TypeError: Si `raw_text`, `doc_id` o `source_path` no son `str`.
        ValueError: Si `doc_id`/`source_path` están vacíos, `chunk_size <= 0`,
            o `not (0 <= overlap < chunk_size)`.
    """
    raise NotImplementedError("TODO: Implementa chunk_with_provenance en starter.py")


def verify_provenance(raw_text: str, chunks: Sequence[DocumentChunk]) -> bool:
    """Audita que todos los chunks cumplan índices secuenciales y `raw_text[s:e] == chunk.text`."""
    raise NotImplementedError("TODO: Implementa verify_provenance en starter.py")
