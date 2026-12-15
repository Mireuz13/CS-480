"""Solución de referencia para w00_13: Testing Determinista sin Red con pytest y Mocking."""
from __future__ import annotations

import os
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx

_DEFAULT_BASE_URL = "https://api.example.com"


class ServiceUnavailableError(RuntimeError):
    """Se lanza cuando se agotan los reintentos por fallos 429/5xx o errores de transporte."""


@dataclass(frozen=True, slots=True)
class ServiceResponse:
    """Resultado exitoso tras consultar el endpoint con soporte de reintentos."""

    status_code: int
    payload: dict[str, Any]
    attempts: int


def load_api_config() -> tuple[str, str]:
    """Lee `LLM_BASE_URL` y `LLM_API_KEY` de `os.environ`."""
    base_url = os.environ.get("LLM_BASE_URL", _DEFAULT_BASE_URL).strip() or _DEFAULT_BASE_URL
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing required environment variable `LLM_API_KEY`.")
    return base_url.rstrip("/"), api_key


def build_mock_response(
    status_code: int,
    json_body: dict[str, Any] | None = None,
    *,
    url: str = "https://api.example.com/v1/health",
    method: str = "GET",
) -> httpx.Response:
    """Construye un `httpx.Response` con `request` adjunto para soportar `raise_for_status()`."""
    request = httpx.Request(method, url)
    if json_body is None:
        return httpx.Response(status_code=status_code, request=request)
    return httpx.Response(status_code=status_code, json=json_body, request=request)


def make_sequence_transport(
    outcomes: Sequence[httpx.Response | Exception],
) -> httpx.MockTransport:
    """Crea un `httpx.MockTransport` que devuelve o lanza `outcomes` secuencialmente."""
    items = list(outcomes)
    index = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal index
        if index >= len(items):
            raise RuntimeError("MockTransport exhausted all scripted outcomes.")
        outcome = items[index]
        index += 1
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return httpx.MockTransport(handler)


def _is_retryable_status(status_code: int) -> bool:
    return status_code == 429 or 500 <= status_code < 600


def fetch_status_with_retry(
    endpoint: str,
    *,
    max_attempts: int = 3,
    transport: httpx.BaseTransport | None = None,
) -> ServiceResponse:
    """Consulta `GET {base_url}/{endpoint}` con reintentos y backoff ante 429/5xx/red."""
    if max_attempts < 1:
        raise ValueError(f"`max_attempts` must be >= 1, got {max_attempts}.")

    base_url, api_key = load_api_config()
    url = f"{base_url}/{endpoint.lstrip('/')}"
    headers = {"Authorization": f"Bearer {api_key}"}

    with httpx.Client(transport=transport, timeout=5.0) as client:
        for attempt in range(1, max_attempts + 1):
            try:
                response = client.get(url, headers=headers)
            except httpx.TransportError as exc:
                if attempt == max_attempts:
                    raise ServiceUnavailableError(
                        f"Transport failed after {max_attempts} attempts: {exc}"
                    ) from exc
                time.sleep(0.1 * attempt)
                continue

            if _is_retryable_status(response.status_code):
                if attempt == max_attempts:
                    raise ServiceUnavailableError(
                        f"Endpoint returned {response.status_code} after {max_attempts} attempts."
                    )
                time.sleep(0.1 * attempt)
                continue

            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object payload from endpoint.")
            return ServiceResponse(status_code=response.status_code, payload=data, attempts=attempt)

    raise ServiceUnavailableError("Unexpected retry loop exit.")


async def async_fetch_completion(
    prompt: str,
    *,
    client: httpx.AsyncClient | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Envía `POST {base_url}/v1/complete` con `{"prompt": prompt}` de forma asíncrona."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("`prompt` must be a non-empty string.")

    base_url, api_key = load_api_config()
    url = f"{base_url}/v1/complete"
    headers = {"Authorization": f"Bearer {api_key}"}
    body = {"prompt": prompt}

    if client is not None:
        response = await client.post(url, headers=headers, json=body)
    else:
        async with httpx.AsyncClient(transport=transport, timeout=5.0) as owned_client:
            response = await owned_client.post(url, headers=headers, json=body)

    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object from completion endpoint.")
    return data
