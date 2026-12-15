"""Suite determinista pytest para #65: Assemble a Reply From a Stream.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections.abc import AsyncIterator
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
StreamAssemblyError = mod.StreamAssemblyError
StreamTruncatedError = mod.StreamTruncatedError
SSEChunk = mod.SSEChunk
ToolCallDelta = mod.ToolCallDelta
TokenUsage = mod.TokenUsage
StreamAssembler = mod.StreamAssembler
parse_sse_chunk = mod.parse_sse_chunk
assemble_stream_reply = mod.assemble_stream_reply
async_assemble_stream_reply = mod.async_assemble_stream_reply


def _sse_line(payload: dict[str, object] | str) -> bytes:
    body = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    return f"data: {body}\n\n".encode()


def test_assembles_text_finish_reason_and_final_usage_chunk() -> None:
    chunks = [
        _sse_line({"choices": [{"index": 0, "delta": {"role": "assistant", "content": None}}]}),
        _sse_line({"choices": [{"index": 0, "delta": {"content": "Hola "}}]}),
        _sse_line({"choices": [{"index": 0, "delta": {"content": "mundo"}}]}),
        _sse_line({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        _sse_line(
            {
                "choices": [],
                "usage": {
                    "prompt_tokens": 15,
                    "completion_tokens": 4,
                    "total_tokens": 19,
                    "prompt_tokens_details": {"cached_tokens": 8},
                    "completion_tokens_details": {"reasoning_tokens": 2},
                },
            }
        ),
        _sse_line("[DONE]"),
    ]

    reply = assemble_stream_reply(chunks)
    assert reply.content == "Hola mundo"
    assert reply.finish_reason == "stop"
    assert reply.tool_calls == ()
    assert reply.chunk_count == 5
    assert reply.usage == TokenUsage(
        prompt_tokens=15,
        completion_tokens=4,
        total_tokens=19,
        cached_tokens=8,
        reasoning_tokens=2,
    )


def test_handles_mid_line_splits_and_mid_utf8_multibyte_splits() -> None:
    raw_stream = (
        b": keepalive ping\r\n\r\n"
        + 'data: {"choices":[{"index":0,"delta":{"content":"Cohete 🚀 y ñ"}}]}\r\n\r\n'.encode()
        + b"data: [DONE]\r\n\r\n"
    )
    # Cortar deliberadamente en trozos de 3 bytes para partir emojis UTF-8 y pares \r\n
    tiny_packets = [raw_stream[i : i + 3] for i in range(0, len(raw_stream), 3)]

    reply = assemble_stream_reply(tiny_packets)
    assert reply.content == "Cohete 🚀 y ñ"
    assert reply.chunk_count == 1


def test_assembles_interleaved_tool_calls_sorted_by_index() -> None:
    chunks = [
        _sse_line(
            {
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 1,
                                    "id": "call_b",
                                    "type": "function",
                                    "function": {"name": "get_time", "arguments": '{"tz":'},
                                }
                            ]
                        },
                    }
                ]
            }
        ),
        _sse_line(
            {
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "call_a",
                                    "type": "function",
                                    "function": {"name": "get_weather", "arguments": '{"city":'},
                                }
                            ]
                        },
                    }
                ]
            }
        ),
        _sse_line(
            {
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {"index": 1, "function": {"arguments": '"UTC"}'}},
                                {"index": 0, "function": {"arguments": '"SCL"}'}},
                            ]
                        },
                        "finish_reason": "tool_calls",
                    }
                ]
            }
        ),
        _sse_line("[DONE]"),
    ]

    reply = assemble_stream_reply(chunks)
    assert reply.finish_reason == "tool_calls"
    assert len(reply.tool_calls) == 2

    tc0, tc1 = reply.tool_calls
    assert tc0.index == 0
    assert tc0.id == "call_a"
    assert tc0.name == "get_weather"
    assert tc0.arguments == '{"city":"SCL"}'
    assert tc0.parsed_arguments() == {"city": "SCL"}

    assert tc1.index == 1
    assert tc1.id == "call_b"
    assert tc1.name == "get_time"
    assert tc1.parsed_arguments() == {"tz": "UTC"}


def test_stream_assembler_supports_direct_sse_chunks_and_snapshot() -> None:
    assembler = StreamAssembler()
    assert assembler.is_done is False

    assembler.feed(SSEChunk(content_delta="Paso 1 "))
    mid = assembler.snapshot()
    assert mid.content == "Paso 1 "
    assert assembler.is_done is False

    assembler.feed(
        SSEChunk(
            tool_call_deltas=(ToolCallDelta(index=0, id="c1", name="ping", arguments_delta="{}"),),
            finish_reason="tool_calls",
        )
    )
    assembler.feed(SSEChunk(is_done=True))
    assert assembler.is_done is True

    final = assembler.finalize()
    assert final.content == "Paso 1 "
    assert final.tool_calls[0].parsed_arguments() == {}


def test_truncated_stream_without_done_raises_stream_truncated_error() -> None:
    chunks = [
        _sse_line({"choices": [{"index": 0, "delta": {"content": "Respuesta parcial"}}]}),
        _sse_line({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
    ]
    with pytest.raises(StreamTruncatedError):
        assemble_stream_reply(chunks)


def test_truncated_mid_line_or_mid_utf8_at_eof_raises_truncated_error() -> None:
    with pytest.raises(StreamTruncatedError):
        assemble_stream_reply([b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: {"unfin'])

    with pytest.raises(StreamTruncatedError):
        assemble_stream_reply([b'data: {"choices":[{"delta":{"content":"\xf0\x9f'])


def test_malformed_json_or_error_event_raises_stream_assembly_error() -> None:
    with pytest.raises(StreamAssemblyError):
        parse_sse_chunk("{not-json")

    with pytest.raises(StreamAssemblyError, match="Stream error"):
        parse_sse_chunk('{"error": {"message": "rate_limit_exceeded"}}')


async def test_async_assemble_stream_reply_works_with_async_generator() -> None:
    async def chunk_gen() -> AsyncIterator[str]:
        yield 'data: {"choices":[{"delta":{"content":"Async "}}]}\n\n'
        yield 'data: {"choices":[{"delta":{"content":"OK"},"finish_reason":"stop"}]}\n\n'
        yield "data: [DONE]\n\n"

    reply = await async_assemble_stream_reply(chunk_gen())
    assert reply.content == "Async OK"
    assert reply.finish_reason == "stop"
    assert reply.chunk_count == 2
