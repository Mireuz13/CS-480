"""Suite determinista pytest para #01: Get the JSON Out of a Model's Reply.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    spec = importlib.util.spec_from_file_location(f"ps_001_{target_file[:-3]}", here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
strip_reasoning_blocks = mod.strip_reasoning_blocks
extract_json_from_reply = mod.extract_json_from_reply


def test_pure_json_object_and_array() -> None:
    assert extract_json_from_reply('{"action": "search", "limit": 5}') == {
        "action": "search",
        "limit": 5,
    }
    assert extract_json_from_reply('[{"id": 1}, {"id": 2}]') == [{"id": 1}, {"id": 2}]


def test_markdown_fenced_json_with_conversational_chatter() -> None:
    reply = (
        "Sure! Here is the structured payload you requested:\n\n"
        "```json\n"
        "{\n"
        '  "tool": "get_weather",\n'
        '  "args": {"city": "Santiago", "metric": true}\n'
        "}\n"
        "```\n"
        "Let me know if you need anything else!"
    )
    assert extract_json_from_reply(reply) == {
        "tool": "get_weather",
        "args": {"city": "Santiago", "metric": True},
    }


def test_multiple_fenced_blocks_skips_non_json_first_block() -> None:
    reply = (
        "You can test the endpoint with curl:\n"
        "```bash\n"
        "curl -X POST https://api.example.com/v1\n"
        "```\n"
        "And the expected output JSON is:\n"
        "```\n"
        '{"ok": true, "latency_ms": 42}\n'
        "```"
    )
    assert extract_json_from_reply(reply) == {"ok": True, "latency_ms": 42}


def test_ignores_json_inside_think_blocks() -> None:
    reply = (
        "<think>\n"
        'Hmm, maybe I should return {"draft": true, "wrong": 1} or broken {json...\n'
        "</think>\n"
        'Final answer: {"approved": true, "score": 0.95}'
    )
    assert extract_json_from_reply(reply) == {"approved": True, "score": 0.95}


def test_unclosed_think_block_raises_value_error() -> None:
    truncated_reasoning = '<THINK>Thinking about returning {"partial": 1} before max_tokens cut me off...'
    assert strip_reasoning_blocks(truncated_reasoning).strip() == ""
    with pytest.raises(ValueError):
        extract_json_from_reply(truncated_reasoning)


def test_handles_braces_and_escaped_quotes_inside_strings() -> None:
    reply = (
        "Result:\n"
        '{"pattern": "use } and ] and \\"quotes\\" safely", "nested": {"count": 2}}\n'
        "Done."
    )
    assert extract_json_from_reply(reply) == {
        "pattern": 'use } and ] and "quotes" safely',
        "nested": {"count": 2},
    }


def test_skips_invalid_braces_in_prose_before_real_json() -> None:
    reply = (
        "Note: template placeholders like {user_name} or [TBD] are not JSON.\n"
        'Actual payload: {"user_name": "Ada", "roles": ["admin", "builder"]}'
    )
    assert extract_json_from_reply(reply) == {
        "user_name": "Ada",
        "roles": ["admin", "builder"],
    }


@pytest.mark.parametrize(
    "bad_reply",
    [
        "",
        "   \n\t  ",
        "I have 42 apples and true confidence, but no object or list.",
        '```json\n{"truncated": [1, 2, \n```',
        '{"unclosed_key": "value"',
    ],
)
def test_invalid_or_missing_json_raises_value_error(bad_reply: str) -> None:
    with pytest.raises(ValueError):
        extract_json_from_reply(bad_reply)
