"""Suite determinista pytest para py_06: Pipelines de Streaming con Generadores O(1).

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import inspect
import os
import sys
import tracemalloc
from collections.abc import Iterator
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
iter_chunks = mod.iter_chunks
filter_non_empty = mod.filter_non_empty
batch_stream = mod.batch_stream
take_n = mod.take_n
stream_word_counts = mod.stream_word_counts
run_streaming_pipeline = mod.run_streaming_pipeline


def test_iter_chunks_splits_cleanly_and_handles_empty() -> None:
    gen = iter_chunks("abcdefg", 3)
    assert inspect.isgenerator(gen)
    assert list(gen) == ["abc", "def", "g"]
    assert list(iter_chunks("", 4)) == []


def test_filter_non_empty_with_strip_true_and_false() -> None:
    lines = ["  hola ", "", "   \t\n  ", "agente  "]
    assert list(filter_non_empty(lines)) == ["hola", "agente"]
    assert list(filter_non_empty(["", "  ", "x"], strip=False)) == ["  ", "x"]


def test_batch_stream_handles_remainder_and_empty_input() -> None:
    assert list(batch_stream([1, 2, 3, 4, 5], 2)) == [(1, 2), (3, 4), (5,)]
    assert list(batch_stream([], 3)) == []


def test_take_n_stops_without_over_consuming_upstream() -> None:
    pulled = 0

    def counting_gen() -> Iterator[int]:
        nonlocal pulled
        i = 0
        while True:
            pulled += 1
            yield i
            i += 1

    zero_stream = take_n(counting_gen(), 0)
    assert list(zero_stream) == []
    assert pulled == 0

    three_stream = take_n(counting_gen(), 3)
    assert list(three_stream) == [0, 1, 2]
    assert pulled == 3


def test_stream_word_counts_yields_per_line_counts_via_yield_from() -> None:
    lines = ["rag agent rag", "", "mcp tool rag"]
    assert list(stream_word_counts(lines)) == [
        ("rag", 2),
        ("agent", 1),
        ("mcp", 1),
        ("tool", 1),
        ("rag", 1),
    ]


def test_pipeline_is_truly_lazy_over_infinite_stream() -> None:
    produced = 0

    def infinite_lines() -> Iterator[str]:
        nonlocal produced
        idx = 0
        while True:
            produced += 1
            yield "" if idx % 2 == 1 else f"tok{idx} tok{idx} end"
            idx += 1

    pipeline = run_streaming_pipeline(infinite_lines(), batch_size=2, limit=2)
    assert inspect.isgenerator(pipeline)
    assert produced == 0  # Construcción 100% perezosa

    batches = list(pipeline)
    assert batches == [
        (("tok0", 2), ("end", 1)),
        (("tok2", 2), ("end", 1)),
    ]
    assert produced <= 4


def test_pipeline_constant_memory_on_large_virtual_stream() -> None:
    large_stream = (f"item_{i} shared" for i in range(50_000))
    pipeline = run_streaming_pipeline(large_stream, batch_size=5)

    tracemalloc.start()
    try:
        count = 0
        for batch in pipeline:
            count += len(batch)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert count == 100_000
    assert peak < 512 * 1024  # < 512 KiB para 100k elementos demuestra O(1)


@pytest.mark.parametrize(
    ("fn_call", "exc_type"),
    [
        (lambda: iter_chunks("abc", 0), ValueError),
        (lambda: iter_chunks("abc", -2), ValueError),
        (lambda: iter_chunks(123, 2), TypeError),  # type: ignore[arg-type]
        (lambda: batch_stream([1, 2], 0), ValueError),
        (lambda: batch_stream([1, 2], -1), ValueError),
        (lambda: take_n([1, 2], -1), ValueError),
        (lambda: run_streaming_pipeline(["a"], batch_size=0), ValueError),
        (lambda: run_streaming_pipeline(["a"], batch_size=2, limit=-1), ValueError),
    ],
)
def test_eager_validation_of_invalid_arguments(
    fn_call: object, exc_type: type[Exception]
) -> None:
    with pytest.raises(exc_type):
        fn_call()  # type: ignore[operator]
