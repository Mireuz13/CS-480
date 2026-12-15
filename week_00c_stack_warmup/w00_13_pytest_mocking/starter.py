"""w00_13: Testing Determinista sin Red con pytest y Mocking (w00_13_pytest_mocking).

Semana: week_00c_stack_warmup
Modo: implement | Stack: pytest + unittest.mock + httpx | Dificultad: warmup

Implementa las utilidades y el cliente HTTP testeable respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_13_pytest_mocking/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx


class ServiceUnavailableError(RuntimeError):
    """Se lanza cuando se agotan los reintentos por fallos 429/5xx o errores de transporte."""


@dataclass(frozen=True, slots=True)
class ServiceResponse:
    """Resultado exitoso tras consultar el endpoint con soporte de reintentos."""

    status_code: int
    payload: dict[str, Any]
    attempts: int


def load_api_config() -> tuple[str, str]:
    """Lee `LLM_BASE_URL` (default `'https://api.example.com'`) y `LLM_API_KEY` de `os.environ`.

    Lanza `RuntimeError` si `LLM_API_KEY` falta o solo contiene espacios.
    """
    raise NotImplementedError("TODO: Implementa load_api_config en starter.py")


def build_mock_response(
    status_code: int,
    json_body: dict[str, Any] | None = None,
    *,
    url: str = "https://api.example.com/v1/health",
    method: str = "GET",
) -> httpx.Response:
    """Construye un `httpx.Response` con `request=httpx.Request(method, url)` adjunto.

    Esto garantiza que `.raise_for_status()` y `.json()` funcionen igual que en producción.
    """
    raise NotImplementedError("TODO: Implementa build_mock_response en starter.py")


def make_sequence_transport(
    outcomes: Sequence[httpx.Response | Exception],
) -> httpx.MockTransport:
    """Crea un `httpx.MockTransport` que devuelve o lanza `outcomes` secuencialmente.

    Si llegan más peticiones que elementos en `outcomes`, el handler debe lanzar `RuntimeError`.
    """
    raise NotImplementedError("TODO: Implementa make_sequence_transport en starter.py")


def fetch_status_with_retry(
    endpoint: str,
    *,
    max_attempts: int = 3,
    transport: httpx.BaseTransport | None = None,
) -> ServiceResponse:
    """Consulta `GET {base_url}/{endpoint}` con reintentos y backoff ante 429/5xx/red.

    Reglas:
    - Valida `max_attempts >= 1` (`ValueError`).
    - Usa `load_api_config()`, `httpx.Client(transport=transport, timeout=5.0)` y `time.sleep(...)`
      (con espera `0.1 * attempt` entre intentos fallidos).
    - Reintenta ante `429`, `500 <= status_code < 600`, o `httpx.TransportError`.
    - Propaga `httpx.HTTPStatusError` inmediatamente en otros códigos `4xx` (ej. 401, 404).
    - Si agota `max_attempts`, lanza `ServiceUnavailableError`.
    """
    raise NotImplementedError("TODO: Implementa fetch_status_with_retry en starter.py")


async def async_fetch_completion(
    prompt: str,
    *,
    client: httpx.AsyncClient | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Envía `POST {base_url}/v1/complete` con `{"prompt": prompt}` de forma asíncrona.

    Si se pasa `client` (por ejemplo un `AsyncClient` mockeado con `AsyncMock`), lo reutiliza
    sin cerrarlo; en caso contrario crea un `httpx.AsyncClient(transport=transport, timeout=5.0)`.
    """
    raise NotImplementedError("TODO: Implementa async_fetch_completion en starter.py")
