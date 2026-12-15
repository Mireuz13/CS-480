"""Suite determinista pytest para #36: Parse JSON From a Stream.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import json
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
IncrementalJsonParser = mod.IncrementalJsonParser
parse_partial_json = mod.parse_partial_json


def test_progressive_streaming_object_and_nested_array() -> None:
    parser = IncrementalJsonParser()
    assert parser.feed("   \n") is None
    assert parser.is_complete is False

    assert parser.feed('{"user": "A') == {"user": "A"}
    assert parser.feed('da", "items": [1, 2') == {"user": "Ada", "items": [1, 2]}
    assert parser.feed(", ") == {"user": "Ada", "items": [1, 2]}
    assert parser.feed("3]}") == {"user": "Ada", "items": [1, 2, 3]}
    assert parser.is_complete is True
    assert parser.finalize() == {"user": "Ada", "items": [1, 2, 3]}


def test_drops_dangling_keys_and_colons_without_value() -> None:
    assert parse_partial_json('{"a": 1, "b') == {"a": 1}
    assert parse_partial_json('{"a": 1, "b"') == {"a": 1}
    assert parse_partial_json('{"a": 1, "b":') == {"a": 1}
    assert parse_partial_json('{"a": 1, "b":   ') == {"a": 1}
    assert parse_partial_json('{"b":') == {}
    assert parse_partial_json('{"a": {"nested": ') == {"a": {}}


def test_handles_escaped_quotes_backslashes_and_partial_unicode_escapes() -> None:
    parser = IncrementalJsonParser()
    assert parser.feed('{"msg": "hi\\') == {"msg": "hi"}
    assert parser.feed('u00') == {"msg": "hi"}
    assert parser.feed('41! \\"ok\\"') == {"msg": 'hiA! "ok"'}
    assert parser.feed('", "dir": "C:\\\\') == {"msg": 'hiA! "ok"', "dir": "C:\\"}
    assert parser.feed('tmp"}') == {"msg": 'hiA! "ok"', "dir": "C:\\tmp"}
    assert parser.is_complete is True


def test_handles_incomplete_numbers_and_literals_without_crashing() -> None:
    assert parse_partial_json("[1, -") == [1]
    assert parse_partial_json("[1, 2.") == [1]
    assert parse_partial_json("[1, 2.5e+") == [1]
    assert parse_partial_json("[1, 2.5e+2") == [1, 250.0]
    assert parse_partial_json('{"ok": tr') == {}
    assert parse_partial_json('{"ok": true, "flag": fal') == {"ok": True}
    assert parse_partial_json('{"ok": true, "none": nul') == {"ok": True}
    assert parse_partial_json('{"ok": true, "none": null}') == {"ok": True, "none": None}


def test_handles_braces_and_brackets_inside_string_values() -> None:
    payload = '{"code": "if (a) { return [1, 2, {\\"x\\": 3}]; }", "ok": true}'
    parser = IncrementalJsonParser()
    for idx in range(1, len(payload)):
        view = parser.feed(payload[idx - 1 : idx])
        if idx >= 10:
            assert isinstance(view, dict)
    final = parser.feed(payload[-1:])
    assert final == json.loads(payload)
    assert parser.is_complete is True


def test_root_array_streaming_and_nested_objects() -> None:
    parser = IncrementalJsonParser()
    assert parser.feed("[") == []
    assert parser.feed('{"id": 1}, {"id": ') == [{"id": 1}, {}]
    assert parser.feed('2, "name": "bo') == [{"id": 1}, {"id": 2, "name": "bo"}]
    assert parser.feed('t"}]') == [{"id": 1}, {"id": 2, "name": "bot"}]
    assert parser.finalize() == [{"id": 1}, {"id": 2, "name": "bot"}]


def test_character_by_character_prefix_invariance() -> None:
    full = {
        "title": "Plan \"Alpha\"",
        "count": -12.5,
        "active": True,
        "meta": None,
        "steps": [{"id": 1, "tags": ["a", "b"]}, {"id": 2, "tags": []}],
    }
    raw = json.dumps(full)
    parser = IncrementalJsonParser()
    last_view = None
    for ch in raw:
        last_view = parser.feed(ch)
        assert last_view is not None
    assert last_view == full
    assert parser.finalize() == full


def test_finalize_raises_on_incomplete_or_empty_stream_and_reset_reuses() -> None:
    parser = IncrementalJsonParser()
    with pytest.raises(ValueError):
        parser.finalize()

    parser.feed('{"incomplete": [1, 2')
    assert parser.is_complete is False
    with pytest.raises(ValueError):
        parser.finalize()

    parser.reset()
    assert parser.current() is None
    assert parser.feed('{"fresh": true}') == {"fresh": True}
    assert parser.finalize() == {"fresh": True}


@pytest.mark.parametrize(
    "bad_payload",
    [
        "42",
        '"just-a-string"',
        '{"a": 1, }',
        "[1, 2, ]",
        '{"n": 01}',
        '{"ok": truex}',
        '{"bad": "\\q"}',
        '{"a": 1} trailing',
    ],
)
def test_invalid_json_syntax_raises_value_error(bad_payload: str) -> None:
    with pytest.raises(ValueError):
        parse_partial_json(bad_payload)
