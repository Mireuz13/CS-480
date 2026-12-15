"""Suite determinista pytest para w00_07: Cliente Asíncrono httpx y Manejo de Errores.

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
LLMClientError = mod.LLMClientError
BadRequestError = mod.BadRequestError
RateLimitError = mod.RateLimitError
ServerError = mod.ServerError
AsyncLLMClient = mod.AsyncLLMClient


async def test_200_returns_parsed_json_and_sends_bearer_auth() -> None:
    captured_headers: dict[str, str] = {}
    captured_body: dict[str, object] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        captured_body.update(json.loads(request.content.decode("utf-8")))
        assert request.method == "POST"
        assert request.url.path == "/v1/chat/completions"
        return httpx.Response(200, json={"id": "resp-1", "content": "Hola"})

    transport = httpx.MockTransport(handler)
    async with AsyncLLMClient(
        api_key="sk-test-secret",
        base_url="https://api.test.local/v1",
        transport=transport,
    ) as client:
        data = await client.post_json("/chat/completions", {"model": "gpt-4o", "prompt": "hi"})

    assert data == {"id": "resp-1", "content": "Hola"}
    assert captured_headers["authorization"] == "Bearer sk-test-secret"
    assert captured_body == {"model": "gpt-4o", "prompt": "hi"}


async def test_400_raises_non_retryable_bad_request_error() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={"error": {"message": "Invalid temperature parameter"}},
        )

    async with AsyncLLMClient("sk-test", transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(BadRequestError) as exc_info:
            await client.post_json("/chat/completions", {"temperature": 99})

    assert exc_info.value.status_code == 400
    assert exc_info.value.retryable is False
    assert "Invalid temperature parameter" in exc_info.value.detail


@pytest.mark.parametrize("status_code", [401, 403, 404, 422])
async def test_other_4xx_errors_map_to_bad_request_error(status_code: int) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"detail": f"client issue {status_code}"})

    async with AsyncLLMClient("sk-test", transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(BadRequestError) as exc_info:
            await client.post_json("/chat/completions", {})

    assert exc_info.value.status_code == status_code
    assert exc_info.value.retryable is False


async def test_429_raises_rate_limit_error_with_numeric_retry_after() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            headers={"Retry-After": "2.5"},
            json={"error": "Rate limit exceeded"},
        )

    async with AsyncLLMClient("sk-test", transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RateLimitError) as exc_info:
            await client.post_json("/chat/completions", {})

    assert exc_info.value.status_code == 429
    assert exc_info.value.retryable is True
    assert exc_info.value.retry_after == 2.5
    assert "Rate limit exceeded" in exc_info.value.detail


async def test_429_without_numeric_retry_after_sets_none() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"},
            text="Too Many Requests",
        )

    async with AsyncLLMClient("sk-test", transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RateLimitError) as exc_info:
            await client.post_json("/chat/completions", {})

    assert exc_info.value.retry_after is None
    assert exc_info.value.retryable is True


@pytest.mark.parametrize("status_code", [500, 502, 503])
async def test_5xx_raises_retryable_server_error(status_code: int) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, text="upstream overloaded")

    async with AsyncLLMClient("sk-test", transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ServerError) as exc_info:
            await client.post_json("/chat/completions", {})

    assert exc_info.value.status_code == status_code
    assert exc_info.value.retryable is True
    assert "upstream overloaded" in exc_info.value.detail


async def test_200_with_invalid_or_non_dict_json_raises_llm_client_error() -> None:
    async def bad_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not-json-at-all")

    async with AsyncLLMClient("sk-test", transport=httpx.MockTransport(bad_json_handler)) as c1:
        with pytest.raises(LLMClientError) as exc1:
            await c1.post_json("/chat/completions", {})
        assert exc1.value.retryable is False

    async def list_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[1, 2, 3])

    async with AsyncLLMClient("sk-test", transport=httpx.MockTransport(list_json_handler)) as c2:
        with pytest.raises(LLMClientError):
            await c2.post_json("/chat/completions", {})


@pytest.mark.parametrize(
    ("api_key", "timeout"),
    [
        ("", 10.0),
        ("   ", 10.0),
        ("sk-ok", 0.0),
        ("sk-ok", -1.0),
        ("sk-ok", float("nan")),
        ("sk-ok", True),
    ],
)
def test_client_init_rejects_invalid_api_key_or_timeout(api_key: str, timeout: float) -> None:
    with pytest.raises(ValueError):
        AsyncLLMClient(api_key=api_key, timeout=timeout)
