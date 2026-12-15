"""Suite determinista pytest para w00_05: Parser Defensivo de JSON Sucio.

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
parse_dirty_json = mod.parse_dirty_json
parse_all_dirty_json = mod.parse_all_dirty_json


def test_parses_clean_json_object_and_list() -> None:
    assert parse_dirty_json('{"tool": "search", "k": 3}') == {"tool": "search", "k": 3}
    assert parse_dirty_json('[{"id": 1}, {"id": 2}]') == [{"id": 1}, {"id": 2}]


def test_parses_markdown_json_fence_with_conversational_chatter() -> None:
    reply = (
        "Claro, aquí tienes la respuesta solicitada:\n\n"
        "```JSON\n"
        "{\n"
        '  "status": "ok",\n'
        '  "items": ["a", "b"]\n'
        "}\n"
        "```\n"
        "Avísame si necesitas algo más."
    )
    assert parse_dirty_json(reply) == {"status": "ok", "items": ["a", "b"]}


def test_fenced_block_takes_priority_over_prose_brackets() -> None:
    reply = (
        "Opción [1] recomendada para el usuario:\n"
        "```json\n"
        '{"choice": 1, "confidence": 0.99}\n'
        "```"
    )
    assert parse_dirty_json(reply) == {"choice": 1, "confidence": 0.99}


def test_ignores_non_json_fenced_blocks_even_if_they_contain_json_strings() -> None:
    reply = (
        "Primero prueba con curl:\n"
        "```bash\n"
        'curl -X POST https://api.test -d \'{"fake": true}\'\n'
        "```\n"
        "Y la respuesta real será:\n"
        "```\n"
        '{"real": true, "code": 200}\n'
        "```"
    )
    assert parse_dirty_json(reply) == {"real": True, "code": 200}
    assert parse_all_dirty_json(reply) == [{"real": True, "code": 200}]


def test_recovers_second_block_when_first_json_block_is_truncated() -> None:
    reply = (
        "Borrador incompleto:\n"
        "```json\n"
        '{"draft": [1, 2\n'
        "```\n"
        "Versión corregida:\n"
        "```json\n"
        '{"final": true, "count": 2}\n'
        "```"
    )
    assert parse_dirty_json(reply) == {"final": True, "count": 2}


def test_handles_braces_and_escaped_quotes_inside_strings() -> None:
    reply = (
        "Resultado generado:\n"
        '{"msg": "usa } y ] con \\"comillas\\"", "nested": {"ok": true}}\n'
        "Fin del mensaje."
    )
    assert parse_dirty_json(reply) == {
        "msg": 'usa } y ] con "comillas"',
        "nested": {"ok": True},
    }


def test_parse_all_dirty_json_handles_multiple_blocks_without_duplicating_nested() -> None:
    reply = (
        "Bloque 1:\n"
        '```json\n{"step": 1, "meta": {"nested": true}}\n```\n'
        'Nota intermedia {placeholder inválido} y luego {"step": 2}\n'
        "Bloque 3:\n"
        '```json\n[{"step": 3}]\n```'
    )
    assert parse_all_dirty_json(reply) == [
        {"step": 1, "meta": {"nested": True}},
        {"step": 2},
        [{"step": 3}],
    ]


@pytest.mark.parametrize(
    "bad_input",
    [
        "",
        "   \n\t ",
        "Tengo 42 tokens y true confianza, pero ningún objeto JSON.",
        "```bash\n{\"inside_bash\": 1}\n```",
        '```json\n{"truncated": [1, 2\n```',
        '{"unclosed": "string',
    ],
)
def test_missing_or_truncated_json_raises_value_error(bad_input: str) -> None:
    with pytest.raises(ValueError):
        parse_dirty_json(bad_input)
    with pytest.raises(ValueError):
        parse_all_dirty_json(bad_input)
