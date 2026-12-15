"""Suite determinista pytest para py_01: Protocolo de Contenedores con TokenBuffer.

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
TokenBuffer = mod.TokenBuffer


def test_empty_buffer_len_truthiness_and_repr() -> None:
    buf = TokenBuffer()
    assert len(buf) == 0
    assert buf.total_chars == 0
    assert not bool(buf)
    assert list(buf) == []
    assert repr(buf) == "TokenBuffer([])"


def test_init_accepts_generator_and_copies_defensively() -> None:
    raw = ["<sys>", "hola"]
    from_list = TokenBuffer(raw)
    raw.append("mutado")

    from_gen = TokenBuffer(tok for tok in ["<sys>", "hola"])
    assert from_list == from_gen
    assert len(from_list) == 2
    assert list(from_list) == ["<sys>", "hola"]


def test_iteration_is_repeatable_and_supports_membership() -> None:
    buf = TokenBuffer(["prompt", "tool", "answer"])
    assert list(buf) == ["prompt", "tool", "answer"]
    assert list(buf) == ["prompt", "tool", "answer"]
    assert "tool" in buf
    assert "missing" not in buf
    assert bool(buf) is True


def test_integer_indexing_positive_negative_and_out_of_bounds() -> None:
    buf = TokenBuffer(["a", "bb", "ccc"])
    assert buf[0] == "a"
    assert buf[1] == "bb"
    assert buf[-1] == "ccc"
    assert buf[-3] == "a"

    with pytest.raises(IndexError):
        _ = buf[3]
    with pytest.raises(IndexError):
        _ = buf[-4]


def test_slicing_returns_new_token_buffer_without_mutating_original() -> None:
    buf = TokenBuffer(["t0", "t1", "t2", "t3"])
    sub = buf[1:3]
    rev = buf[::-1]
    tail = buf[-2:]

    assert isinstance(sub, TokenBuffer)
    assert isinstance(rev, TokenBuffer)
    assert isinstance(tail, TokenBuffer)
    assert sub == TokenBuffer(["t1", "t2"])
    assert rev == TokenBuffer(["t3", "t2", "t1", "t0"])
    assert tail == TokenBuffer(["t2", "t3"])
    assert list(buf) == ["t0", "t1", "t2", "t3"]


def test_add_concatenates_without_mutating_operands() -> None:
    left = TokenBuffer(["sys", "user"])
    right = TokenBuffer(["assistant", "done"])
    combined = left + right

    assert isinstance(combined, TokenBuffer)
    assert combined == TokenBuffer(["sys", "user", "assistant", "done"])
    assert list(left) == ["sys", "user"]
    assert list(right) == ["assistant", "done"]


def test_equality_and_not_implemented_protocol() -> None:
    a = TokenBuffer(["hello", "world"])
    b = TokenBuffer(["hello", "world"])
    c = TokenBuffer(["world", "hello"])

    assert a == b
    assert a != c
    assert (a == ["hello", "world"]) is False
    assert a.__eq__(["hello", "world"]) is NotImplemented


def test_repr_and_total_chars() -> None:
    buf = TokenBuffer(["hi", "agent", "!"])
    assert repr(buf) == "TokenBuffer(['hi', 'agent', '!'])"
    assert buf.total_chars == 8


@pytest.mark.parametrize(
    "bad_tokens",
    [
        "raw-string",
        b"raw-bytes",
        ["ok", 123],
        ["ok", None],
    ],
)
def test_invalid_init_inputs_raise_type_error(bad_tokens: object) -> None:
    with pytest.raises(TypeError):
        TokenBuffer(bad_tokens)


def test_invalid_operands_and_indices_raise_type_error() -> None:
    buf = TokenBuffer(["a", "b"])
    with pytest.raises(TypeError):
        _ = buf + ["c"]
    with pytest.raises(TypeError):
        _ = buf["0"]
    with pytest.raises(TypeError):
        _ = buf[True]
