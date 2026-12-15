"""Suite determinista pytest para #60: Make Your First Model Call.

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
ModelResponse = mod.ModelResponse
ModelAPIError = mod.ModelAPIError
build_request_payload = mod.build_request_payload
parse_api_response = mod.parse_api_response
MinimalModelClient = mod.MinimalModelClient
call_model = mod.call_model


def test_build_request_payload_for_chat_completions_and_responses() -> None:
    messages = [
        {"role": "system", "content": "Sé breve."},
        {"role": "user", "content": "Explica BPE."},
        {"role": "assistant", "content": "Byte Pair Encoding."},
        {"role": "user", "content": "Dame un ejemplo."},
    ]
    chat_body = build_request_payload(
        messages,
        model="gpt-4o-mini",
        api_style="chat_completions",
        max_tokens=128,
        temperature=0.3,
    )
    assert chat_body == {
        "model": "gpt-4o-mini",
        "messages": messages,
        "max_tokens": 128,
        "temperature": 0.3,
    }

    resp_body = build_request_payload(
        messages,
        model="gpt-4o-mini",
        api_style="responses",
        max_tokens=64,
        temperature=0.0,
    )
    assert resp_body == {
        "model": "gpt-4o-mini",
        "instructions": "Sé breve.",
        "input": messages[1:],
        "max_output_tokens": 64,
        "temperature": 0.0,
    }


def test_chat_completions_mock_transport_happy_path() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-01",
                "model": "gpt-4o-mini",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Hola, ingeniero."},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 19, "completion_tokens": 5, "total_tokens": 24},
            },
        )

    client = MinimalModelClient(
        api_key="sk-offline-test",
        model="gpt-4o-mini",
        transport=httpx.MockTransport(handler),
    )
    reply = client.complete(
        [
            {"role": "system", "content": "Responde en español."},
            {"role": "user", "content": "Saluda"},
        ]
    )

    assert captured["method"] == "POST"
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["auth"] == "Bearer sk-offline-test"
    assert reply == ModelResponse(
        content="Hola, ingeniero.",
        stop_reason="stop",
        input_tokens=19,
        output_tokens=5,
        model="gpt-4o-mini",
    )


def test_responses_api_mock_transport_extracts_nested_output_and_incomplete_reason() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "id": "resp-99",
                "model": "gpt-4.1-mini",
                "status": "incomplete",
                "incomplete_details": {"reason": "max_output_tokens"},
                "output": [
                    {"type": "reasoning", "summary": []},
                    {
                        "type": "message",
                        "role": "assistant",
                        "content": [
                            {"type": "output_text", "text": "Paso 1. "},
                            {"type": "output_text", "text": "Paso 2..."},
                        ],
                    },
                ],
                "usage": {"input_tokens": 31, "output_tokens": 16},
            },
        )

    reply = call_model(
        [{"role": "user", "content": "Lista pasos"}],
        api_key="sk-test",
        model="gpt-4.1-mini",
        base_url="https://gateway.local/v1/",
        api_style="responses",
        max_tokens=16,
        transport=httpx.MockTransport(handler),
    )

    assert captured["url"] == "https://gateway.local/v1/responses"
    assert reply == ModelResponse(
        content="Paso 1. Paso 2...",
        stop_reason="max_output_tokens",
        input_tokens=31,
        output_tokens=16,
        model="gpt-4.1-mini",
    )


def test_responses_api_supports_top_level_output_text_and_completed_status() -> None:
    reply = parse_api_response(
        {
            "model": "o4-mini",
            "status": "completed",
            "output_text": "OK",
            "usage": {"input_tokens": 8, "output_tokens": 1},
        },
        api_style="responses",
    )
    assert reply == ModelResponse(
        content="OK",
        stop_reason="stop",
        input_tokens=8,
        output_tokens=1,
        model="o4-mini",
    )


def test_chat_completions_handles_list_content_and_null_content() -> None:
    list_reply = parse_api_response(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": [{"type": "text", "text": "A"}, {"type": "text", "text": "B"}],
                    },
                    "finish_reason": "stop",
                }
            ]
        },
        api_style="chat_completions",
    )
    assert list_reply == ModelResponse(
        content="AB",
        stop_reason="stop",
        input_tokens=0,
        output_tokens=0,
        model="",
    )

    null_reply = parse_api_response(
        {
            "choices": [
                {
                    "message": {"role": "assistant", "content": None},
                    "finish_reason": "length",
                }
            ]
        },
        api_style="chat_completions",
    )
    assert null_reply.content == ""
    assert null_reply.stop_reason == "length"


@pytest.mark.parametrize("status_code", [401, 429, 503])
def test_http_error_statuses_raise_model_api_error_with_status_code(status_code: int) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(status_code, json={"error": {"message": "rejected"}})
    )
    client = MinimalModelClient(api_key="sk-test", transport=transport)
    with pytest.raises(ModelAPIError) as exc_info:
        client.complete([{"role": "user", "content": "Hola"}])

    assert exc_info.value.status_code == status_code
    assert "rejected" in exc_info.value.response_body


def test_non_json_or_transport_failure_raises_model_api_error() -> None:
    html_transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text="<html>Bad Gateway</html>")
    )
    with pytest.raises(ModelAPIError):
        call_model(
            [{"role": "user", "content": "Hola"}],
            api_key="sk-test",
            transport=html_transport,
        )

    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(ModelAPIError):
        call_model(
            [{"role": "user", "content": "Hola"}],
            api_key="sk-test",
            transport=httpx.MockTransport(boom),
        )


def test_validation_guards_prevent_http_call_on_bad_inputs() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    transport = httpx.MockTransport(handler)
    with pytest.raises(ValueError):
        MinimalModelClient(api_key="   ", transport=transport)
    with pytest.raises(ValueError):
        call_model([], api_key="sk-test", transport=transport)
    with pytest.raises(ValueError):
        call_model([{"role": "hacker", "content": "hi"}], api_key="sk-test", transport=transport)
    with pytest.raises(ValueError):
        call_model(
            [{"role": "system", "content": "only system"}],
            api_key="sk-test",
            api_style="responses",
            transport=transport,
        )
    assert called is False


@pytest.mark.live
def test_live_openai_model_call() -> None:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        pytest.skip("Set OPENAI_API_KEY to execute the live model call test.")

    reply = call_model(
        [{"role": "user", "content": "Reply with the single word: OK"}],
        api_key=api_key,
        model=os.environ.get("CS480_OPENAI_MODEL", "gpt-4o-mini"),
        max_tokens=16,
    )
    assert len(reply.content.strip()) > 0
    assert reply.input_tokens > 0
    assert reply.output_tokens > 0
