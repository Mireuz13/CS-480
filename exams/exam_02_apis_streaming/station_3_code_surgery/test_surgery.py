"""Suite determinista pytest para Estación 3 — Cirugía de Código (exam_02_apis_streaming).

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"exam_02_station_3_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolCallAssembly = mod.ToolCallAssembly
StreamAssembly = mod.StreamAssembly
assemble_sse_stream = mod.assemble_sse_stream


def _sse_event(payload: dict[str, Any]) -> bytes:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


def test_smoke_empty_stream() -> None:
    assert assemble_sse_stream([]) == StreamAssembly(
        text="",
        tool_calls=(),
        finish_reason=None,
        prompt_tokens=0,
        completion_tokens=0,
        done_seen=False,
    )


def test_smoke_single_chunk_ascii_events_and_done() -> None:
    chunks = [
        _sse_event({"choices": [{"delta": {"content": "Hola "}, "finish_reason": None}]}),
        _sse_event({"choices": [{"delta": {"content": "mundo"}, "finish_reason": "stop"}]}),
        b"data: [DONE]\n\n",
    ]
    assert assemble_sse_stream(chunks) == StreamAssembly(
        text="Hola mundo",
        tool_calls=(),
        finish_reason="stop",
        prompt_tokens=0,
        completion_tokens=0,
        done_seen=True,
    )


def test_smoke_simple_tool_call_in_order() -> None:
    chunks = [
        _sse_event(
            {
                "choices": [
                    {
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "call_abc",
                                    "function": {"name": "get_weather", "arguments": '{"city":'},
                                }
                            ]
                        },
                        "finish_reason": None,
                    }
                ]
            }
        ),
        _sse_event(
            {
                "choices": [
                    {
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "function": {"arguments": '"Lima"}'},
                                }
                            ]
                        },
                        "finish_reason": "tool_calls",
                    }
                ]
            }
        ),
        b"data: [DONE]\n\n",
    ]
    result = assemble_sse_stream(chunks)
    assert result.done_seen is True
    assert result.finish_reason == "tool_calls"
    assert result.tool_calls == (
        ToolCallAssembly(
            index=0,
            call_id="call_abc",
            name="get_weather",
            arguments_json='{"city":"Lima"}',
        ),
    )


def test_tcp_split_inside_json_and_split_crlf_delimiter() -> None:
    raw_stream = (
        b'data: {"choices":[{"delta":{"content":"Hola "},"finish_reason":null}]}\r\n\r\n'
        b'data: {"choices":[{"delta":{"content":"mundo"},"finish_reason":"stop"}]}\r\n\r\n'
        b"data: [DONE]\r\n\r\n"
    )
    # Cortes deliberados dentro del JSON, en \r|\n y en \r\n\r|\n
    split_points = [18, 45, 72, 104, 159]
    chunks: list[bytes] = []
    prev = 0
    for idx in split_points:
        chunks.append(raw_stream[prev:idx])
        prev = idx
    chunks.append(raw_stream[prev:])

    result = assemble_sse_stream(chunks)
    assert result.text == "Hola mundo"
    assert result.finish_reason == "stop"
    assert result.done_seen is True


def test_split_multibyte_utf8_across_chunks() -> None:
    payload = _sse_event(
        {"choices": [{"delta": {"content": "Señal € 🚀"}, "finish_reason": "stop"}]}
    )
    # Cortamos exactamente a mitad de 'ñ' (\xc3|\xb1), '€' (\xe2|\x82\xac) y '🚀' (\xf0\x9f|\x9a\x80)
    n_tilde_idx = payload.index(b"\xc3\xb1") + 1
    euro_idx = payload.index(b"\xe2\x82\xac") + 1
    rocket_idx = payload.index(b"\xf0\x9f\x9a\x80") + 2

    chunks = [
        payload[:n_tilde_idx],
        payload[n_tilde_idx:euro_idx],
        payload[euro_idx:rocket_idx],
        payload[rocket_idx:],
        b"data: [DONE]\n\n",
    ]
    result = assemble_sse_stream(chunks)
    assert result.text == "Señal € 🚀"
    assert result.finish_reason == "stop"
    assert result.done_seen is True


def test_sse_spec_no_space_after_colon_comments_and_multiline_data() -> None:
    chunks = [
        b": keepalive ping\n\n",
        b'event: delta\nid: evt_1\ndata:{"choices":[{"delta":{"content":"Parte 1 "}}]}\n\n',
        (
            b'data: {"choices":[{"delta":\n'
            b'data: {"content":"Parte 2"},"finish_reason":"stop"}]}\n\n'
        ),
        b"data:[DONE]\n\n",
    ]
    result = assemble_sse_stream(chunks)
    assert result.text == "Parte 1 Parte 2"
    assert result.finish_reason == "stop"
    assert result.done_seen is True


def test_usage_only_chunk_with_empty_choices_list() -> None:
    chunks = [
        _sse_event({"choices": [{"delta": {"content": "OK"}, "finish_reason": "stop"}]}),
        _sse_event(
            {
                "choices": [],
                "usage": {"prompt_tokens": 312, "completion_tokens": 48},
            }
        ),
        b"data: [DONE]\n\n",
    ]
    result = assemble_sse_stream(chunks)
    assert result.text == "OK"
    assert result.finish_reason == "stop"
    assert result.prompt_tokens == 312
    assert result.completion_tokens == 48
    assert result.done_seen is True


def test_out_of_order_tool_calls_with_repeated_name_and_id() -> None:
    chunks = [
        _sse_event(
            {
                "choices": [
                    {
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 1,
                                    "id": "call_1",
                                    "function": {"name": "search_docs", "arguments": '{"q":'},
                                }
                            ]
                        }
                    }
                ]
            }
        ),
        _sse_event(
            {
                "choices": [
                    {
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "call_0",
                                    "function": {"name": "get_user", "arguments": '{"uid":'},
                                },
                                {
                                    "index": 1,
                                    "id": "call_1",
                                    "function": {"name": "search_docs", "arguments": '"sse"}'},
                                },
                            ]
                        }
                    }
                ]
            }
        ),
        _sse_event(
            {
                "choices": [
                    {
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "call_0",
                                    "function": {"name": "get_user", "arguments": "7}"},
                                }
                            ]
                        },
                        "finish_reason": "tool_calls",
                    }
                ]
            }
        ),
        b"data: [DONE]\n\n",
    ]
    result = assemble_sse_stream(chunks)
    assert result.tool_calls == (
        ToolCallAssembly(
            index=0,
            call_id="call_0",
            name="get_user",
            arguments_json='{"uid":7}',
        ),
        ToolCallAssembly(
            index=1,
            call_id="call_1",
            name="search_docs",
            arguments_json='{"q":"sse"}',
        ),
    )


def test_stops_at_done_without_consuming_trailing_chunks() -> None:
    consumed: list[int] = []

    def chunk_stream() -> Iterator[bytes]:
        consumed.append(1)
        yield _sse_event({"choices": [{"delta": {"content": "Final"}, "finish_reason": "stop"}]})
        consumed.append(2)
        yield b"data: [DONE]\n\n"
        consumed.append(3)
        yield _sse_event({"choices": [{"delta": {"content": " LEAKED"}}]})

    result = assemble_sse_stream(chunk_stream())
    assert result.text == "Final"
    assert result.done_seen is True
    assert consumed == [1, 2]


def test_one_shot_generator_and_truncated_stream_without_done() -> None:
    def truncated_stream() -> Iterator[bytes]:
        yield b'data: {"choices":[{"delta":{"content":"Comp'
        yield b'leto"},"finish_reason":null}]}\n\n'
        # Fragmento final truncado en red: JSON incompleto + byte UTF-8 colgado sin \n\n
        yield b'data: {"choices":[{"delta":{"content":"cortado\xc3'

    result = assemble_sse_stream(truncated_stream())
    assert result == StreamAssembly(
        text="Completo",
        tool_calls=(),
        finish_reason=None,
        prompt_tokens=0,
        completion_tokens=0,
        done_seen=False,
    )
