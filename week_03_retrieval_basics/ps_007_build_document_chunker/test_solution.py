"""Suite determinista pytest para #07: Build a Document Chunker.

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
chunk_text = mod.chunk_text
split_sentences = mod.split_sentences
chunk_by_sentences = mod.chunk_by_sentences


def test_chunk_text_respects_word_boundaries_and_max_size() -> None:
    text = (
        "El reembolso completo aplica dentro de cuarenta y ocho horas hábiles "
        "siempre que el pedido no haya sido despachado."
    )
    chunks = chunk_text(text, chunk_size=34, overlap=8, respect_word_boundary=True)

    assert len(chunks) >= 3
    assert all(0 < len(c) <= 34 for c in chunks)
    # Ninguna palabra válida del texto debe quedar mutilada en los bordes
    words = set(text.split())
    for chunk in chunks:
        for token in chunk.split():
            assert token in words


def test_chunk_text_overlap_preserves_boundary_continuity() -> None:
    text = "uno dos tres cuatro cinco seis siete ocho nueve diez"
    chunks = chunk_text(text, chunk_size=22, overlap=10, respect_word_boundary=True)

    assert len(chunks) >= 3
    # Cada par de chunks adyacentes debe compartir al menos una palabra puente
    for prev_chunk, next_chunk in zip(chunks, chunks[1:], strict=False):
        prev_words = prev_chunk.split()
        next_words = next_chunk.split()
        assert any(w in next_words for w in prev_words[-2:])


def test_chunk_text_hard_slice_mode_ignores_word_boundaries() -> None:
    chunks = chunk_text("abcdefghij", chunk_size=4, overlap=1, respect_word_boundary=False)
    assert chunks == ["abcd", "defg", "ghij"]


def test_chunk_text_handles_unbroken_token_or_url_without_infinite_loop() -> None:
    long_url = "https://api.example.com/v2/resources/" + "a" * 180
    text = f"Visita {long_url} ahora."

    chunks = chunk_text(text, chunk_size=50, overlap=10, respect_word_boundary=True)
    assert len(chunks) >= 4
    assert all(0 < len(c) <= 50 for c in chunks)
    assert chunks[-1].endswith("ahora.")


def test_chunk_text_word_longer_than_overlap_does_not_loop_or_shrink() -> None:
    text = "alpha " + ("x" * 18) + " " + ("y" * 8)
    chunks = chunk_text(text, chunk_size=24, overlap=4, respect_word_boundary=True)
    assert chunks == ["alpha " + ("x" * 18), "y" * 8]


def test_chunk_text_empty_whitespace_and_short_document() -> None:
    assert chunk_text("", chunk_size=50, overlap=10) == []
    assert chunk_text("   \n\t  ", chunk_size=50, overlap=10) == []
    assert chunk_text("   hola mundo  ", chunk_size=50, overlap=10) == ["hola mundo"]


@pytest.mark.parametrize(
    ("chunk_size", "overlap"),
    [
        (0, 0),
        (-10, 0),
        (20, -1),
        (20, 20),
        (20, 35),
    ],
)
def test_chunk_text_invalid_parameters_raise_value_error(chunk_size: int, overlap: int) -> None:
    with pytest.raises(ValueError):
        chunk_text("texto de prueba válido", chunk_size=chunk_size, overlap=overlap)


def test_split_sentences_and_chunk_by_sentences_with_overlap() -> None:
    text = (
        "RAG combina memoria paramétrica con un índice FAISS. "
        "El modelo BERT pesa 110M parámetros y alcanzó 44.5 EM! "
        "Consulta https://arxiv.org/abs/2005.11401 para más detalles? "
        "El índice puede actualizarse en caliente."
    )
    sentences = split_sentences(text)
    assert len(sentences) == 4
    assert "44.5 EM!" in sentences[1]
    assert "https://arxiv.org/abs/2005.11401" in sentences[2]

    chunks = chunk_by_sentences(text, max_chars=125, overlap_sentences=1)
    assert len(chunks) >= 3
    assert all(len(c) <= 125 for c in chunks)
    # Verifica solapamiento de oración entre chunks contiguos
    assert sentences[1] in chunks[0] and sentences[1] in chunks[1]


def test_chunk_by_sentences_handles_oversized_sentence_and_large_overlap() -> None:
    long_sentence = ("palabra " * 30).strip() + "."
    text = f"Inicio corto. {long_sentence} Cierre final."

    chunks = chunk_by_sentences(text, max_chars=60, overlap_sentences=5)
    assert len(chunks) >= 4
    assert all(0 < len(c) <= 60 for c in chunks)
    assert chunks[0] == "Inicio corto."
    assert chunks[-1] == "Cierre final."

    with pytest.raises(ValueError):
        chunk_by_sentences(text, max_chars=0, overlap_sentences=0)
    with pytest.raises(ValueError):
        chunk_by_sentences(text, max_chars=50, overlap_sentences=-1)
