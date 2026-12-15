"""Suite determinista pytest para w00_08: Lector de Streams SSE con httpx.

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

import httpx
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
SSEStreamResult = mod.SSEStreamResult
parse_sse_data_line = mod.parse_sse_data_line
extract_delta_text = mod.extract_delta_text
read_sse_stream = mod.read_sse_stream


class _ChunkedByteStream(httpx.SyncByteStream):
    """Stream síncrono que emite fragmentos arbitrarios de bytes para simular red real."""

    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks

    def __iter__(self) -> Iterator[bytes]:
        yield from self._chunks


def test_parse_sse_data_line_handles_comments_headers_done_and_json() -> None:
    assert parse_sse_data_line("") is None
    assert parse_sse_data_line(": keep-alive") is None
    assert parse_sse_data_line("event: message") is None
    assert parse_sse_data_line("id: 99") is None
    assert parse_sse_data_line("data:   ") is None
    assert parse_sse_data_line("data: [DONE]") == "[DONE]"
    assert parse_sse_data_line('data: {"choices": [{"delta": {"content": "hi"}}]}') == {
        "choices": [{"delta": {"content": "hi"}}]
    }


def test_parse_sse_data_line_rejects_malformed_or_non_object_json() -> None:
    with pytest.raises(ValueError):
        parse_sse_data_line('data: {"unclosed": true')
    with pytest.raises(ValueError):
        parse_sse_data_line("data: [1, 2, 3]")


def test_extract_delta_text_supports_openai_anthropic_and_empty_deltas() -> None:
    assert extract_delta_text({"choices": [{"delta": {"content": "Hola"}}]}) == "Hola"
    assert extract_delta_text({"choices": [{"delta": {"role": "assistant"}}]}) == ""
    assert extract_delta_text({"choices": [{"delta": {"content": None}}]}) == ""
    assert extract_delta_text({"delta": {"type": "text_delta", "text": "Mundo"}}) == "Mundo"
    assert extract_delta_text({"delta": "direct"}) == "direct"
    assert extract_delta_text({"text": "fallback"}) == "fallback"


def test_read_sse_stream_openai_happy_path_with_done() -> None:
    sse_bytes = (
        b'data: {"choices": [{"delta": {"role": "assistant"}, "finish_reason": null}]}\n\n'
        b'data: {"choices": [{"delta": {"content": "Hola "}, "finish_reason": null}]}\n\n'
        b'data: {"choices": [{"delta": {"content": "agente"}, "finish_reason": "stop"}]}\n\n'
        b"data: [DONE]\n\n"
    )
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, stream=_ChunkedByteStream([sse_bytes]))
    )

    result = read_sse_stream(
        "https://api.example.com/v1/chat/completions",
        payload={"model": "gpt-4o-mini", "stream": True},
        transport=transport,
    )

    assert isinstance(result, SSEStreamResult)
    assert result.full_text == "Hola agente"
    assert len(result.events) == 3
    assert result.finish_reason == "stop"
    assert result.done_received is True


def test_read_sse_stream_handles_fragmented_utf8_and_glued_chunks() -> None:
    # Un evento partido en 3 chunks, incluyendo emoji UTF-8 de 4 bytes partido a la mitad,
    # seguido de dos eventos pegados en un único chunk con terminadores CRLF.
    full_payload = (
        'data: {"choices": [{"delta": {"content": "¡Café 🚀"}}]}\r\n\r\n'
        'data: {"choices": [{"delta": {"content": " listo!"}}]}\r\n\r\n'
        "data: [DONE]\r\n\r\n"
    ).encode()

    # Partir exactamente dentro de los bytes multibyte del emoji 🚀 y entre líneas
    rocket_pos = full_payload.index("🚀".encode())
    chunks = [
        full_payload[:25],
        full_payload[25 : rocket_pos + 2],
        full_payload[rocket_pos + 2 : rocket_pos + 18],
        full_payload[rocket_pos + 18 :],
    ]
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, stream=_ChunkedByteStream(chunks))
    )

    result = read_sse_stream("https://api.example.com/stream", transport=transport)
    assert result.full_text == "¡Café 🚀 listo!"
    assert len(result.events) == 2
    assert result.done_received is True


def test_read_sse_stream_invokes_on_text_callback_in_real_time() -> None:
    chunks = [
        b'data: {"choices": [{"delta": {"role": "assistant"}}]}\n\n',
        b'data: {"choices": [{"delta": {"content": "Uno"}}]}\n\n',
        b": heartbeat\n\n",
        b'data: {"choices": [{"delta": {"content": " Dos"}}]}\n\n',
        b"data: [DONE]\n\n",
    ]
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, stream=_ChunkedByteStream(chunks))
    )

    seen_deltas: list[str] = []
    result = read_sse_stream(
        "https://api.example.com/stream",
        transport=transport,
        on_text=seen_deltas.append,
    )

    assert seen_deltas == ["Uno", " Dos"]
    assert result.full_text == "Uno Dos"


def test_read_sse_stream_stops_at_done_and_ignores_trailing_events() -> None:
    chunks = [
        b'data: {"delta": {"text": "Primer tramo"}}\n\n',
        b"data: [DONE]\n\n",
        b'data: {"delta": {"text": " NO DEBE LEERSE"}}\n\n',
        b"data: {broken_json_after_done\n\n",
    ]
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, stream=_ChunkedByteStream(chunks))
    )

    result = read_sse_stream("https://api.example.com/stream", transport=transport)
    assert result.full_text == "Primer tramo"
    assert len(result.events) == 1
    assert result.done_received is True


def test_read_sse_stream_without_done_marker_sets_done_received_false() -> None:
    chunks = [
        b'event: content_block_delta\ndata: {"delta": {"text": "Parcial"}}\n\n',
        b'event: message_delta\ndata: {"stop_reason": "max_tokens"}\n\n',
    ]
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, stream=_ChunkedByteStream(chunks))
    )

    result = read_sse_stream("https://api.example.com/stream", transport=transport)
    assert result.full_text == "Parcial"
    assert result.finish_reason == "max_tokens"
    assert result.done_received is False


def test_read_sse_stream_forwards_post_payload_and_headers() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, stream=_ChunkedByteStream([b"data: [DONE]\n\n"]))

    result = read_sse_stream(
        "https://api.example.com/v1/chat/completions",
        payload={"model": "gpt-4o-mini", "stream": True},
        headers={"Authorization": "Bearer test-secret"},
        transport=httpx.MockTransport(handler),
    )

    assert captured == {
        "method": "POST",
        "auth": "Bearer test-secret",
        "body": {"model": "gpt-4o-mini", "stream": True},
    }
    assert result.done_received is True


def test_read_sse_stream_raises_on_http_error_or_corrupt_json() -> None:
    error_transport = httpx.MockTransport(
        lambda request: httpx.Response(429, json={"error": "rate_limited"})
    )
    with pytest.raises(httpx.HTTPStatusError):
        read_sse_stream("https://api.example.com/stream", transport=error_transport)

    corrupt_transport = httpx.MockTransport(
        lambda request: httpx.Response(200, stream=_ChunkedByteStream([b"data: {broken\n\n"]))
    )
    with pytest.raises(ValueError):
        read_sse_stream("https://api.example.com/stream", transport=corrupt_transport)
