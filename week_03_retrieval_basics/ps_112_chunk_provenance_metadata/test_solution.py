"""Suite determinista pytest para #112: Tell Each Chunk Where It Came From.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ChunkProvenance = mod.ChunkProvenance
DocumentChunk = mod.DocumentChunk
extract_markdown_sections = mod.extract_markdown_sections
chunk_with_provenance = mod.chunk_with_provenance
verify_provenance = mod.verify_provenance


def test_exact_slice_invariant_preserves_multiple_spaces_tabs_and_newlines() -> None:
    raw_text = (
        "   Inicio   con   cuatro espacios\n\n"
        "\tSegunda línea con\ttab y   doble   espacio.\n"
        "Cierre final con  espacios   irregulares."
    )
    chunks = chunk_with_provenance(
        raw_text,
        doc_id="doc_ws",
        source_path="docs/format.md",
        chunk_size=45,
        overlap=10,
    )

    assert len(chunks) >= 3
    assert verify_provenance(raw_text, chunks) is True
    for chunk in chunks:
        p = chunk.provenance
        assert raw_text[p.char_start : p.char_end] == chunk.text
        assert p.doc_id == "doc_ws"
        assert p.source_path == "docs/format.md"


def test_repeated_identical_paragraphs_have_distinct_increasing_offsets_and_sections() -> None:
    repeated_clause = "Cláusula estándar: sujeto a términos vigentes sin excepciones."
    raw_text = (
        "# Sección Uno\n"
        f"{repeated_clause}\n\n"
        "# Sección Dos\n"
        f"{repeated_clause}\n"
    )
    chunks = chunk_with_provenance(
        raw_text,
        doc_id="contract_01",
        source_path="legal/contract.md",
        chunk_size=85,
        overlap=0,
    )

    # Localizamos los chunks que contienen la cláusula repetida (no deben apuntar al mismo offset)
    matching = [c for c in chunks if "Cláusula estándar" in c.text]
    assert len(matching) == 2
    assert matching[0].provenance.char_start < matching[1].provenance.char_start
    assert matching[0].provenance.section_title == "Sección Uno"
    assert matching[1].provenance.section_title == "Sección Dos"
    assert verify_provenance(raw_text, chunks) is True


def test_markdown_section_tracking_before_headings_and_ignoring_code_comments() -> None:
    raw_text = (
        "Preámbulo antes de cualquier título.\n\n"
        "# Autenticación\n"
        "Usa tokens rotativos.\n\n"
        "```python\n"
        "# Comentario dentro de código NO es encabezado\n"
        "token = 'abc'\n"
        "```\n\n"
        "## Límites de Tasa\n"
        "Máximo 100 peticiones por minuto.\n"
    )
    sections = extract_markdown_sections(raw_text)
    assert [title for _, title in sections] == ["Autenticación", "Límites de Tasa"]

    chunks = chunk_with_provenance(
        raw_text,
        doc_id="api_guide",
        source_path="docs/api.md",
        chunk_size=40,
        overlap=0,
    )
    assert chunks[0].provenance.section_title is None
    assert any(c.provenance.section_title == "Autenticación" for c in chunks)
    assert chunks[-1].provenance.section_title == "Límites de Tasa"
    assert verify_provenance(raw_text, chunks) is True


def test_hard_slice_mode_preserves_exact_offsets_and_provenance() -> None:
    raw_text = "0123456789   ABCDEFGHIJ"
    chunks = chunk_with_provenance(
        raw_text,
        doc_id="raw_bin",
        source_path="data/raw.txt",
        chunk_size=10,
        overlap=3,
        respect_word_boundary=False,
    )
    assert len(chunks) >= 3
    assert verify_provenance(raw_text, chunks) is True
    assert chunks[0].provenance.char_start == 0
    assert chunks[0].provenance.char_end == 10


def test_verify_provenance_detects_corrupted_offsets_duplicates_and_bad_indices() -> None:
    raw_text = "Uno dos tres cuatro cinco seis"
    chunks = chunk_with_provenance(
        raw_text,
        doc_id="d1",
        source_path="s.md",
        chunk_size=14,
        overlap=2,
    )
    assert verify_provenance(raw_text, chunks) is True

    bad_slice = DocumentChunk(
        text="modificado",
        provenance=chunks[0].provenance,
    )
    assert verify_provenance(raw_text, [bad_slice, *chunks[1:]]) is False

    bad_index = DocumentChunk(
        text=chunks[0].text,
        provenance=ChunkProvenance(
            doc_id="d1",
            chunk_index=5,
            char_start=chunks[0].provenance.char_start,
            char_end=chunks[0].provenance.char_end,
            source_path="s.md",
            section_title=None,
        ),
    )
    assert verify_provenance(raw_text, [bad_index]) is False

    # Offsets no crecientes (como si usara .find() en párrafo repetido)
    dup_offset = DocumentChunk(
        text=chunks[0].text,
        provenance=ChunkProvenance(
            doc_id="d1",
            chunk_index=1,
            char_start=chunks[0].provenance.char_start,
            char_end=chunks[0].provenance.char_end,
            source_path="s.md",
            section_title=None,
        ),
    )
    assert verify_provenance(raw_text, [chunks[0], dup_offset]) is False


def test_empty_and_whitespace_only_documents_return_empty_list() -> None:
    assert chunk_with_provenance("", doc_id="d1", source_path="a.md") == []
    assert chunk_with_provenance("   \n\t ", doc_id="d1", source_path="a.md") == []
    assert verify_provenance("", []) is True


def test_long_unbroken_token_preserves_provenance_invariant() -> None:
    raw_text = "# Enlace\n" + ("Z" * 160)
    chunks = chunk_with_provenance(
        raw_text,
        doc_id="link_doc",
        source_path="links.md",
        chunk_size=45,
        overlap=10,
    )
    assert len(chunks) >= 4
    assert verify_provenance(raw_text, chunks) is True


@pytest.mark.parametrize(
    ("doc_id", "source_path", "chunk_size", "overlap"),
    [
        ("", "a.md", 50, 10),
        ("d1", "   ", 50, 10),
        ("d1", "a.md", 0, 0),
        ("d1", "a.md", 20, -1),
        ("d1", "a.md", 20, 20),
    ],
)
def test_invalid_arguments_raise_value_error(
    doc_id: str,
    source_path: str,
    chunk_size: int,
    overlap: int,
) -> None:
    with pytest.raises(ValueError):
        chunk_with_provenance(
            "Contenido válido",
            doc_id=doc_id,
            source_path=source_path,
            chunk_size=chunk_size,
            overlap=overlap,
        )
