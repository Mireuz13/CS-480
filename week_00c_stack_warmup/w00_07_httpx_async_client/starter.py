"""w00_07: Cliente Asíncrono httpx y Manejo de Errores HTTP (w00_07_httpx_async_client).

Semana: week_00c_stack_warmup
Modo: implement | Stack: stack | Dificultad: warmup

Implementa `AsyncLLMClient`.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_07_httpx_async_client/test_solution.py -v
"""
from __future__ import annotations

from typing import Any

import httpx


class LLMClientError(Exception):
    """Error base estructurado para respuestas fallidas o inválidas de la API LLM."""

    def __init__(self, status_code: int, detail: str, *, retryable: bool = False) -> None:
        super().__init__(f"HTTP {status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail
        self.retryable = retryable


class BadRequestError(LLMClientError):
    """Error 4xx (excepto 429): fallo del cliente no reintentable."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(status_code=status_code, detail=detail, retryable=False)


class RateLimitError(LLMClientError):
    """Error 429: cuota excedida, reintentable respetando `retry_after`."""

    def __init__(
        self,
        detail: str,
        retry_after: float | None = None,
        status_code: int = 429,
    ) -> None:
        super().__init__(status_code=status_code, detail=detail, retryable=True)
        self.retry_after = retry_after


class ServerError(LLMClientError):
    """Error 5xx: fallo transitorio del servidor remoto, reintentable."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(status_code=status_code, detail=detail, retryable=True)


class AsyncLLMClient:
    """Cliente HTTP asíncrono sobre `httpx.AsyncClient` con autenticación Bearer.

    Debe:
    - Validar `api_key` no vacío y `timeout > 0` (`ValueError`).
    - Configurar `httpx.AsyncClient` con `base_url`, `transport`, `timeout` y
      header `Authorization: Bearer <api_key>`.
    - Soportar `async with AsyncLLMClient(...) as client:` y `await client.aclose()`.
    - Implementar `post_json(endpoint, payload)` diferenciando `2xx`, `400`/`4xx`,
      `429` (parseando `Retry-After`) y `5xx`.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.example.com/v1",
        *,
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        raise NotImplementedError("TODO: Implementa AsyncLLMClient.__init__ en starter.py")

    async def __aenter__(self) -> AsyncLLMClient:
        raise NotImplementedError("TODO: Implementa AsyncLLMClient.__aenter__ en starter.py")

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        raise NotImplementedError("TODO: Implementa AsyncLLMClient.__aexit__ en starter.py")

    async def aclose(self) -> None:
        """Cierra la sesión subyacente de `httpx.AsyncClient`."""
        raise NotImplementedError("TODO: Implementa AsyncLLMClient.aclose en starter.py")

    async def post_json(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Envía una petición POST JSON y clasifica la respuesta HTTP."""
        raise NotImplementedError("TODO: Implementa AsyncLLMClient.post_json en starter.py")
