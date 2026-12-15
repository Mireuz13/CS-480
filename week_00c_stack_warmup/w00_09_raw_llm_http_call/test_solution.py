"""Suite determinista pytest para w00_09: Petición HTTP Cruda a una API LLM.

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
RawLLMReply = mod.RawLLMReply
build_openai_chat_request = mod.build_openai_chat_request
parse_raw_llm_response = mod.parse_raw_llm_response
call_llm_raw = mod.call_llm_raw


def test_build_openai_chat_request_with_and_without_system_prompt() -> None:
    basic = build_openai_chat_request("gpt-4o-mini", "Hola")
    assert basic == {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": "Hola"}],
        "max_tokens": 256,
        "temperature": 0.0,
    }

    with_sys = build_openai_chat_request(
        "gpt-4o-mini",
        "Resume",
        system_prompt="Sé conciso.",
        max_tokens=64,
        temperature=0.2,
    )
    assert with_sys["messages"] == [
        {"role": "system", "content": "Sé conciso."},
        {"role": "user", "content": "Resume"},
    ]
    assert with_sys["max_tokens"] == 64
    assert with_sys["temperature"] == 0.2


@pytest.mark.parametrize(
    ("model", "prompt", "max_tokens"),
    [
        ("", "hola", 10),
        ("gpt-4o-mini", "   ", 10),
        ("gpt-4o-mini", "hola", 0),
        ("gpt-4o-mini", "hola", -5),
    ],
)
def test_build_openai_chat_request_validates_inputs(
    model: str, prompt: str, max_tokens: int
) -> None:
    with pytest.raises(ValueError):
        build_openai_chat_request(model, prompt, max_tokens=max_tokens)


def test_call_llm_raw_openai_happy_path_via_mock_transport() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["content_type"] = request.headers.get("content-type")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-123",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "42"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 14, "completion_tokens": 2, "total_tokens": 16},
            },
        )

    reply = call_llm_raw(
        "Responde 42",
        api_key="sk-test-123",
        model="gpt-4o-mini",
        system_prompt="Solo números.",
        transport=httpx.MockTransport(handler),
    )

    assert captured == {
        "url": "https://api.openai.com/v1/chat/completions",
        "auth": "Bearer sk-test-123",
        "content_type": "application/json",
        "body": {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "Solo números."},
                {"role": "user", "content": "Responde 42"},
            ],
            "max_tokens": 256,
            "temperature": 0.0,
        },
    }
    assert reply == RawLLMReply(
        content="42",
        stop_reason="stop",
        input_tokens=14,
        output_tokens=2,
    )


def test_call_llm_raw_anthropic_happy_path_with_custom_base_url() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["x_api_key"] = request.headers.get("x-api-key")
        captured["version"] = request.headers.get("anthropic-version")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "id": "msg_01",
                "content": [
                    {"type": "text", "text": "Parte 1. "},
                    {"type": "tool_use", "id": "tu_1", "name": "noop", "input": {}},
                    {"type": "text", "text": "Parte 2."},
                ],
                "stop_reason": "max_tokens",
                "usage": {"input_tokens": 21, "output_tokens": 9},
            },
        )

    reply = call_llm_raw(
        "Hola Claude",
        api_key="sk-ant-test",
        model="claude-3-5-haiku-latest",
        provider="anthropic",
        system_prompt="Ayuda breve.",
        base_url="https://proxy.internal/anthropic/v1/",
        max_tokens=128,
        transport=httpx.MockTransport(handler),
    )

    assert captured["url"] == "https://proxy.internal/anthropic/v1/messages"
    assert captured["x_api_key"] == "sk-ant-test"
    assert captured["version"] == "2023-06-01"
    assert captured["body"] == {
        "model": "claude-3-5-haiku-latest",
        "max_tokens": 128,
        "temperature": 0.0,
        "system": "Ayuda breve.",
        "messages": [{"role": "user", "content": "Hola Claude"}],
    }
    assert reply == RawLLMReply(
        content="Parte 1. Parte 2.",
        stop_reason="max_tokens",
        input_tokens=21,
        output_tokens=9,
    )


def test_parse_raw_llm_response_handles_missing_usage_and_none_content() -> None:
    reply = parse_raw_llm_response(
        {
            "choices": [
                {
                    "message": {"role": "assistant", "content": None},
                    "finish_reason": "length",
                }
            ]
        },
        provider="openai",
    )
    assert reply == RawLLMReply(
        content="",
        stop_reason="length",
        input_tokens=0,
        output_tokens=0,
    )


def test_parse_raw_llm_response_rejects_bad_structure_or_provider() -> None:
    with pytest.raises(ValueError):
        parse_raw_llm_response({"choices": []}, provider="openai")
    with pytest.raises(ValueError):
        parse_raw_llm_response({"content": "not-a-list"}, provider="anthropic")
    with pytest.raises(ValueError):
        parse_raw_llm_response({}, provider="unsupported")


def test_call_llm_raw_rejects_empty_api_key_without_making_http_request() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    with pytest.raises(ValueError):
        call_llm_raw("Hola", api_key="   ", transport=httpx.MockTransport(handler))
    assert called is False


def test_call_llm_raw_raises_http_status_error_on_401_and_429() -> None:
    for status in (401, 429, 500):
        transport = httpx.MockTransport(
            lambda request, code=status: httpx.Response(code, json={"error": "failed"})
        )
        with pytest.raises(httpx.HTTPStatusError):
            call_llm_raw("Hola", api_key="sk-test", transport=transport)


def test_call_llm_raw_raises_value_error_on_non_json_200_response() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text="<html>Bad Gateway</html>")
    )
    with pytest.raises(ValueError):
        call_llm_raw("Hola", api_key="sk-test", transport=transport)


@pytest.mark.live
def test_live_llm_http_call() -> None:
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not openai_key and not anthropic_key:
        pytest.skip("Set OPENAI_API_KEY or ANTHROPIC_API_KEY to run live HTTP call test.")

    if openai_key:
        reply = call_llm_raw(
            "Reply with the single word: OK",
            api_key=openai_key,
            model=os.environ.get("CS480_OPENAI_MODEL", "gpt-4o-mini"),
            provider="openai",
            max_tokens=16,
        )
    else:
        reply = call_llm_raw(
            "Reply with the single word: OK",
            api_key=anthropic_key,
            model=os.environ.get("CS480_ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
            provider="anthropic",
            max_tokens=16,
        )

    assert len(reply.content.strip()) > 0
    assert reply.input_tokens > 0
    assert reply.output_tokens > 0
