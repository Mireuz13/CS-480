"""Solución de referencia para w00_07: Cliente Asíncrono httpx y Manejo de Errores HTTP."""
from __future__ import annotations

import math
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


def _parse_retry_after(header_value: str | None) -> float | None:
    """Convierte `Retry-After` numérico a segundos `float`, o `None` si no aplica."""
    if header_value is None:
        return None
    try:
        parsed = float(header_value.strip())
    except ValueError:
        return None
    if math.isnan(parsed) or math.isinf(parsed) or parsed < 0.0:
        return None
    return parsed


def _extract_error_detail(response: httpx.Response) -> str:
    """Extrae un mensaje de error legible desde cuerpo JSON o texto plano."""
    try:
        body = response.json()
    except ValueError:
        text = response.text.strip()
        return text or f"HTTP {response.status_code}"

    if isinstance(body, dict):
        error_field = body.get("error")
        if isinstance(error_field, dict):
            msg = error_field.get("message")
            if isinstance(msg, str):
                return msg
        if isinstance(error_field, str):
            return error_field
        for key in ("detail", "message"):
            if isinstance(body.get(key), str):
                return str(body[key])
    return response.text.strip() or f"HTTP {response.status_code}"


class AsyncLLMClient:
    """Cliente HTTP asíncrono sobre `httpx.AsyncClient` con autenticación Bearer."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.example.com/v1",
        *,
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("api_key must be a non-empty string.")
        if isinstance(timeout, bool) or math.isnan(timeout) or timeout <= 0.0:
            raise ValueError(f"timeout must be > 0, got {timeout!r}.")

        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={
                "Authorization": f"Bearer {api_key.strip()}",
                "Content-Type": "application/json",
            },
            timeout=timeout,
            transport=transport,
        )

    async def __aenter__(self) -> AsyncLLMClient:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Cierra la sesión subyacente de `httpx.AsyncClient`."""
        await self._client.aclose()

    async def post_json(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Envía una petición POST JSON y mapea códigos HTTP a resultados o errores."""
        response = await self._client.post(endpoint, json=payload)
        status = response.status_code

        if 200 <= status < 300:
            try:
                data = response.json()
            except ValueError as exc:
                raise LLMClientError(
                    status_code=status,
                    detail="Response body is not valid JSON.",
                    retryable=False,
                ) from exc
            if not isinstance(data, dict):
                raise LLMClientError(
                    status_code=status,
                    detail=f"Expected JSON object payload, got {type(data).__name__}.",
                    retryable=False,
                )
            return data

        detail = _extract_error_detail(response)
        if status == 429:
            retry_after = _parse_retry_after(response.headers.get("Retry-After"))
            raise RateLimitError(detail=detail, retry_after=retry_after, status_code=status)
        if 400 <= status < 500:
            raise BadRequestError(status_code=status, detail=detail)
        if status >= 500:
            raise ServerError(status_code=status, detail=detail)

        raise LLMClientError(status_code=status, detail=detail, retryable=False)
