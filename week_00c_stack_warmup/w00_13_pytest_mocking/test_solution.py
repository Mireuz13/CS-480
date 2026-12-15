"""Suite determinista pytest para w00_13: Patrones reales de mocking sin red.

Demuestra y verifica 3 patrones:
1. `monkeypatch` (variables de entorno y `time.sleep`).
2. `unittest.mock` (`patch.object`, `MagicMock` y `AsyncMock` + `build_mock_response`).
3. `httpx.MockTransport` (`make_sequence_transport` y transporte asíncrono).

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, patch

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
ServiceUnavailableError = mod.ServiceUnavailableError
ServiceResponse = mod.ServiceResponse
load_api_config = mod.load_api_config
build_mock_response = mod.build_mock_response
make_sequence_transport = mod.make_sequence_transport
fetch_status_with_retry = mod.fetch_status_with_retry
async_fetch_completion = mod.async_fetch_completion


# --- Patrón 1: monkeypatch ---


def test_pattern1_monkeypatch_env_vars_and_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-local-test")
    monkeypatch.setenv("LLM_BASE_URL", "https://mock.llm.internal/")
    assert load_api_config() == ("https://mock.llm.internal", "sk-local-test")

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="LLM_API_KEY"):
        load_api_config()


def test_pattern1_monkeypatch_time_sleep_avoids_real_waiting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-test")
    sleeps: list[float] = []
    monkeypatch.setattr(time, "sleep", sleeps.append)

    transport = make_sequence_transport(
        [
            build_mock_response(500, {"error": "temp"}),
            build_mock_response(429, {"error": "rate_limit"}),
            build_mock_response(200, {"status": "healthy"}),
        ]
    )

    res = fetch_status_with_retry("/v1/health", max_attempts=3, transport=transport)
    assert res == ServiceResponse(status_code=200, payload={"status": "healthy"}, attempts=3)
    assert sleeps == [pytest.approx(0.1), pytest.approx(0.2)]


# --- Patrón 2: unittest.mock (patch / MagicMock / AsyncMock) ---


def test_pattern2_build_mock_response_supports_raise_for_status() -> None:
    ok_resp = build_mock_response(200, {"ok": True})
    ok_resp.raise_for_status()
    assert ok_resp.json() == {"ok": True}

    err_resp = build_mock_response(503, {"error": "down"})
    with pytest.raises(httpx.HTTPStatusError):
        err_resp.raise_for_status()


def test_pattern2_unittest_mock_patch_httpx_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-patch")
    monkeypatch.setattr(time, "sleep", lambda _: None)

    mock_client = MagicMock()
    mock_client.get.side_effect = [
        build_mock_response(503, {"error": "unavailable"}),
        build_mock_response(200, {"status": "recovered"}),
    ]
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_client
    mock_cm.__exit__.return_value = False

    with patch.object(httpx, "Client", return_value=mock_cm) as patched_client:
        res = fetch_status_with_retry("v1/health", max_attempts=3)

    assert patched_client.call_count == 1
    assert mock_client.get.call_count == 2
    assert res == ServiceResponse(status_code=200, payload={"status": "recovered"}, attempts=2)


async def test_pattern2_unittest_mock_async_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-async-mock")

    fake_client = MagicMock(spec=httpx.AsyncClient)
    fake_client.post = AsyncMock(
        return_value=build_mock_response(
            200,
            {"reply": "mocked-async"},
            url="https://api.example.com/v1/complete",
            method="POST",
        )
    )

    result = await async_fetch_completion("Explica mocking", client=fake_client)
    assert result == {"reply": "mocked-async"}
    fake_client.post.assert_awaited_once_with(
        "https://api.example.com/v1/complete",
        headers={"Authorization": "Bearer sk-async-mock"},
        json={"prompt": "Explica mocking"},
    )


# --- Patrón 3: httpx.MockTransport ---


def test_pattern3_mock_transport_retries_transport_error_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-transport")
    monkeypatch.setattr(time, "sleep", lambda _: None)

    req = httpx.Request("GET", "https://api.example.com/v1/health")
    transport = make_sequence_transport(
        [
            httpx.ConnectError("connection reset", request=req),
            build_mock_response(200, {"status": "ok"}),
        ]
    )

    res = fetch_status_with_retry("/v1/health", max_attempts=2, transport=transport)
    assert res.attempts == 2
    assert res.payload == {"status": "ok"}


def test_pattern3_mock_transport_aborts_immediately_on_4xx_non_429(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-401")
    sleeps: list[float] = []
    monkeypatch.setattr(time, "sleep", sleeps.append)

    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(401, json={"error": "invalid_key"})

    with pytest.raises(httpx.HTTPStatusError):
        fetch_status_with_retry(
            "/v1/health",
            max_attempts=3,
            transport=httpx.MockTransport(handler),
        )

    assert calls == 1
    assert sleeps == []


def test_pattern3_mock_transport_exhaustion_raises_service_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-exhaust")
    monkeypatch.setattr(time, "sleep", lambda _: None)

    transport = make_sequence_transport(
        [
            build_mock_response(502),
            build_mock_response(503),
        ]
    )
    with pytest.raises(ServiceUnavailableError):
        fetch_status_with_retry("/v1/health", max_attempts=2, transport=transport)

    with pytest.raises(RuntimeError, match="exhausted"):
        with httpx.Client(transport=transport) as client:
            client.get("https://api.example.com/v1/health")


async def test_pattern3_async_fetch_completion_with_mock_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-async-transport")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.local")
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"reply": "Hola sin red"})

    out = await async_fetch_completion(
        "Ping",
        transport=httpx.MockTransport(handler),
    )
    assert out == {"reply": "Hola sin red"}
    assert seen == {
        "url": "https://llm.local/v1/complete",
        "auth": "Bearer sk-async-transport",
        "body": {"prompt": "Ping"},
    }
