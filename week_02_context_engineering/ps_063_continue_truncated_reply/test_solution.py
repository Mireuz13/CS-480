"""Suite determinista pytest para #63: Handle the Reply That Got Cut Off."""
from __future__ import annotations

import copy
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
TokenUsage = mod.TokenUsage
ModelChunk = mod.ModelChunk
ContinuedReply = mod.ContinuedReply
find_boundary_overlap = mod.find_boundary_overlap
merge_reply_chunks = mod.merge_reply_chunks
complete_truncated_reply = mod.complete_truncated_reply


class ScriptedContinuationModel:
    """Mock determinista que emite chunks predefinidos y registra los historiales enviados."""

    def __init__(self, chunks: list[object]) -> None:
        self._chunks = list(chunks)
        self.calls: list[list[dict[str, str]]] = []

    def generate(self, messages: list[dict[str, str]]) -> object:
        self.calls.append(copy.deepcopy(messages))
        if not self._chunks:
            raise AssertionError("No scripted chunks remaining.")
        return self._chunks.pop(0)


def test_complete_reply_without_truncation_makes_single_call() -> None:
    model = ScriptedContinuationModel(
        [
            ModelChunk(
                content="Respuesta completa.",
                finish_reason="stop",
                usage=TokenUsage(input_tokens=40, output_tokens=10),
            )
        ]
    )
    res = complete_truncated_reply(model, [{"role": "user", "content": "Resume esto"}])
    assert isinstance(res, ContinuedReply)
    assert res.content == "Respuesta completa."
    assert res.finish_reason == "stop"
    assert res.continuations == 0
    assert res.total_calls == 1
    assert res.was_truncated is False
    assert res.usage == TokenUsage(input_tokens=40, output_tokens=10)
    assert res.usage.total_tokens == 50
    assert res.chunks == ("Respuesta completa.",)


def test_stitches_clean_split_without_inserting_spaces() -> None:
    model = ScriptedContinuationModel(
        [
            ModelChunk(
                content='{"status": "ok", "message": "oper',
                finish_reason="length",
                usage=TokenUsage(input_tokens=50, output_tokens=20),
            ),
            ModelChunk(
                content='ation completed"}',
                finish_reason="stop",
                usage=TokenUsage(input_tokens=75, output_tokens=8),
            ),
        ]
    )
    res = complete_truncated_reply(model, [{"role": "user", "content": "JSON"}])
    assert res.content == '{"status": "ok", "message": "operation completed"}'
    assert res.finish_reason == "stop"
    assert res.continuations == 1
    assert res.total_calls == 2
    assert res.was_truncated is False
    assert res.usage == TokenUsage(input_tokens=125, output_tokens=28)
    assert res.usage.total_tokens == 153


def test_deduplicates_suffix_prefix_overlap_at_boundary() -> None:
    model = ScriptedContinuationModel(
        [
            ModelChunk(
                content="El límite aprobado es de cincu",
                finish_reason="length",
                usage=TokenUsage(input_tokens=100, output_tokens=50),
            ),
            ModelChunk(
                content="cincuenta millones de tokens.",
                finish_reason="stop",
                usage=TokenUsage(input_tokens=120, output_tokens=12),
            ),
        ]
    )
    res = complete_truncated_reply(model, [{"role": "user", "content": "Detalle"}])
    assert res.content == "El límite aprobado es de cincuenta millones de tokens."
    assert res.usage.input_tokens == 220
    assert res.usage.output_tokens == 62
    assert res.usage.total_tokens == 282


def test_multiple_continuations_pass_accumulated_text_and_consolidate_usage() -> None:
    model = ScriptedContinuationModel(
        [
            ModelChunk("Paso 1: validar ", "length", TokenUsage(10, 5)),
            ModelChunk("validar esquema. Paso 2: eje", "length", TokenUsage(20, 7)),
            ModelChunk("ejecutar pruebas.", "stop", TokenUsage(30, 6)),
        ]
    )
    res = complete_truncated_reply(
        model,
        [{"role": "system", "content": "Sys"}, {"role": "user", "content": "Plan"}],
        max_continuations=3,
    )
    assert res.content == "Paso 1: validar esquema. Paso 2: ejecutar pruebas."
    assert res.continuations == 2
    assert res.total_calls == 3
    assert res.was_truncated is False
    assert res.usage == TokenUsage(60, 18)
    assert res.usage.total_tokens == 78

    # En la segunda continuación el contexto debe llevar ya el texto empalmado de chunks 1+2.
    assert model.calls[2][2] == {
        "role": "assistant",
        "content": "Paso 1: validar esquema. Paso 2: eje",
    }
    assert model.calls[2][3]["role"] == "user"


def test_stops_at_max_continuations_and_marks_truncated() -> None:
    model = ScriptedContinuationModel(
        [
            ModelChunk("Parte A ", "length", TokenUsage(10, 10)),
            ModelChunk("Parte B ", "length", TokenUsage(20, 10)),
            ModelChunk("Parte C", "length", TokenUsage(30, 10)),
            ModelChunk("NO DEBE LLAMARSE", "stop", TokenUsage(40, 10)),
        ]
    )
    res = complete_truncated_reply(
        model,
        [{"role": "user", "content": "Texto largo"}],
        max_continuations=2,
    )
    assert res.content == "Parte A Parte B Parte C"
    assert res.continuations == 2
    assert res.total_calls == 3
    assert res.was_truncated is True
    assert res.finish_reason == "length"
    assert res.usage == TokenUsage(60, 30)
    assert len(model.calls) == 3


def test_zero_max_continuations_makes_exactly_one_call() -> None:
    model = ScriptedContinuationModel([ModelChunk("Cortado...", "length", TokenUsage(15, 5))])
    res = complete_truncated_reply(
        model,
        [{"role": "user", "content": "Hola"}],
        max_continuations=0,
    )
    assert res.content == "Cortado..."
    assert res.continuations == 0
    assert res.total_calls == 1
    assert res.was_truncated is True
    assert res.usage == TokenUsage(15, 5)


def test_aborts_early_on_empty_or_pure_repeat_continuation_under_length() -> None:
    model = ScriptedContinuationModel(
        [
            ModelChunk("Prefijo estable XYZ", "length", TokenUsage(10, 5)),
            ModelChunk("XYZ", "length", TokenUsage(15, 2)),
            ModelChunk("NO DEBE EJECUTARSE", "stop", TokenUsage(20, 5)),
        ]
    )
    res = complete_truncated_reply(
        model,
        [{"role": "user", "content": "Sigue"}],
        max_continuations=5,
    )
    assert res.content == "Prefijo estable XYZ"
    assert res.continuations == 1
    assert res.total_calls == 2
    assert res.was_truncated is True
    assert res.usage == TokenUsage(25, 7)


def test_empty_stop_continuation_after_length_completes_cleanly() -> None:
    model = ScriptedContinuationModel(
        [
            ModelChunk("Justo al borde.", "length", TokenUsage(10, 10)),
            ModelChunk("", "stop", TokenUsage(18, 0)),
        ]
    )
    res = complete_truncated_reply(model, [{"role": "user", "content": "Fin"}])
    assert res.content == "Justo al borde."
    assert res.continuations == 1
    assert res.was_truncated is False
    assert res.finish_reason == "stop"
    assert res.usage == TokenUsage(28, 10)


def test_does_not_mutate_caller_messages() -> None:
    model = ScriptedContinuationModel(
        [
            ModelChunk("Uno ", "length", TokenUsage(5, 2)),
            ModelChunk("Dos", "stop", TokenUsage(8, 2)),
        ]
    )
    original = [{"role": "user", "content": "Cuenta"}]
    snapshot = copy.deepcopy(original)

    complete_truncated_reply(model, original)
    assert original == snapshot


def test_find_boundary_overlap_and_merge_helpers_and_validation() -> None:
    assert find_boundary_overlap("", "abc") == 0
    assert find_boundary_overlap("abc", "") == 0
    assert find_boundary_overlap("abcde", "cdefg") == 3
    assert find_boundary_overlap("aaaaa", "aaab") == 3
    assert find_boundary_overlap("abcdef", "defghi", max_overlap=2) == 0
    assert find_boundary_overlap("abcdef", "defghi", max_overlap=3) == 3

    merged, delta = merge_reply_chunks("hola mun", "mundo!")
    assert merged == "hola mundo!"
    assert delta == "do!"

    with pytest.raises(ValueError):
        complete_truncated_reply(ScriptedContinuationModel([]), [], max_continuations=1)
    with pytest.raises(ValueError):
        complete_truncated_reply(
            ScriptedContinuationModel([]),
            [{"role": "user", "content": "hi"}],
            max_continuations=-1,
        )
