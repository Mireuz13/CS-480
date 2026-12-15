"""Suite determinista pytest para w00_02: Streaming Perezoso de Tokens con Generadores.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import dataclasses
import importlib.util
import inspect
import os
import sys
import tracemalloc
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
TokenChunk = mod.TokenChunk
stream_tokens = mod.stream_tokens
stream_chunks = mod.stream_chunks


def test_stream_tokens_words_only_and_generator_laziness() -> None:
    sample = "  Hola   agente\tde\nproducción!  "
    gen = stream_tokens(sample)
    assert inspect.isgenerator(gen)
    assert next(gen) == "Hola"
    assert next(gen) == "agente"
    assert list(gen) == ["de", "producción!"]


def test_stream_tokens_preserves_whitespace_losslessly() -> None:
    sample = "  Hola   agente\n\tlisto! "
    tokens = list(stream_tokens(sample, include_whitespace=True))
    assert tokens == ["  ", "Hola", "   ", "agente", "\n\t", "listo!", " "]
    assert "".join(tokens) == sample


def test_stream_tokens_handles_empty_and_whitespace_only() -> None:
    assert list(stream_tokens("")) == []
    assert list(stream_tokens("", include_whitespace=True)) == []
    assert list(stream_tokens("   \n\t  ")) == []
    assert list(stream_tokens("   \n\t  ", include_whitespace=True)) == ["   \n\t  "]


def test_stream_tokens_constant_memory_without_list_materialization() -> None:
    large_text = "token " * 80_000
    gen = stream_tokens(large_text)
    assert inspect.isgenerator(gen)

    tracemalloc.start()
    try:
        count = 0
        for tok in gen:
            count += len(tok)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert count == 400_000
    assert peak < 128 * 1024


def test_token_chunk_is_frozen_slotted_dataclass() -> None:
    chunk = TokenChunk(index=0, text="Hola", is_final=False)
    assert dataclasses.is_dataclass(TokenChunk)
    assert hasattr(TokenChunk, "__slots__")
    assert not hasattr(chunk, "__dict__")
    assert chunk.index == 0
    assert chunk.text == "Hola"
    assert chunk.is_final is False

    with pytest.raises(dataclasses.FrozenInstanceError):
        chunk.text = "mutated"  # type: ignore[misc]


def test_stream_chunks_emits_indexed_chunks_with_single_final_flag() -> None:
    gen = stream_chunks("abcdefghij", chunk_size=4)
    assert inspect.isgenerator(gen)
    chunks = list(gen)
    assert chunks == [
        TokenChunk(index=0, text="abcd", is_final=False),
        TokenChunk(index=1, text="efgh", is_final=False),
        TokenChunk(index=2, text="ij", is_final=True),
    ]
    assert "".join(c.text for c in chunks) == "abcdefghij"


def test_stream_chunks_exact_multiple_larger_chunk_and_empty() -> None:
    exact = list(stream_chunks("abcdef", chunk_size=3))
    assert exact == [
        TokenChunk(index=0, text="abc", is_final=False),
        TokenChunk(index=1, text="def", is_final=True),
    ]

    single = list(stream_chunks("hi", chunk_size=10))
    assert single == [TokenChunk(index=0, text="hi", is_final=True)]

    assert list(stream_chunks("", chunk_size=4)) == []


def test_stream_chunks_constant_memory_on_large_text() -> None:
    large_text = "x" * 200_000
    gen = stream_chunks(large_text, chunk_size=16)
    assert inspect.isgenerator(gen)

    tracemalloc.start()
    try:
        chunks_seen = 0
        final_count = 0
        for chunk in gen:
            chunks_seen += 1
            if chunk.is_final:
                final_count += 1
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert chunks_seen == 12_500
    assert final_count == 1
    assert peak < 128 * 1024


@pytest.mark.parametrize(
    ("fn_call", "exc_type"),
    [
        (lambda: stream_tokens(123), TypeError),  # type: ignore[arg-type]
        (lambda: stream_chunks(123, 4), TypeError),  # type: ignore[arg-type]
        (lambda: stream_chunks("abc", 0), ValueError),
        (lambda: stream_chunks("abc", -5), ValueError),
        (lambda: stream_chunks("abc", True), ValueError),
    ],
)
def test_eager_validation_of_bad_arguments(
    fn_call: object, exc_type: type[Exception]
) -> None:
    with pytest.raises(exc_type):
        fn_call()  # type: ignore[operator]
