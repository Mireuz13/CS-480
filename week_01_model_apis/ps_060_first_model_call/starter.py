"""#60: Make Your First Model Call (ps_060_first_model_call).

Semana: week_01_model_apis
Modo: implement | Stack: live | Dificultad: easy

Implementa las funciones y `MinimalModelClient` respetando firmas y type hints.
Ejecuta offline:
    uv run pytest week_01_model_apis/ps_060_first_model_call/test_solution.py -v -m "not live"
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import httpx

ApiStyle = Literal["chat_completions", "responses"]


@dataclass(frozen=True, slots=True)
class ModelResponse:
    """Respuesta normalizada de una llamada a una API de chat/responses."""

    content: str
    stop_reason: str
    input_tokens: int
    output_tokens: int
    model: str = ""


class ModelAPIError(RuntimeError):
    """Error estructurado de transporte, HTTP o payload devuelto por la API del modelo."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        response_body: str = "",
    ) -> None:
        self.status_code = status_code
        self.response_body = response_body
        super().__init__(message)


def build_request_payload(
    messages: Sequence[Mapping[str, str]],
    *,
    model: str,
    api_style: ApiStyle = "chat_completions",
    max_tokens: int = 256,
    temperature: float = 0.0,
) -> dict[str, Any]:
    """Construye y valida el payload JSON para `/chat/completions` o `/responses`.

    Reglas:
    - `model` no vacío, `messages` no vacío, cada mensaje con `role` en
      `{"system", "developer", "user", "assistant"}` y `content` de tipo `str`.
    - `max_tokens > 0` (y no `bool`) y `0.0 <= temperature <= 2.0`.
    - Para `"responses"`, agrupa mensajes `system`/`developer` en `"instructions"` (si existen)
      y coloca el resto en `"input"`, exigiendo al menos un mensaje en `"input"`.
    """
    raise NotImplementedError("TODO: Implementa build_request_payload en starter.py")


def parse_api_response(
    payload: Mapping[str, Any],
    *,
    api_style: ApiStyle = "chat_completions",
) -> ModelResponse:
    """Extrae `content`, `stop_reason`, `input_tokens`, `output_tokens` y `model`."""
    raise NotImplementedError("TODO: Implementa parse_api_response en starter.py")


class MinimalModelClient:
    """Cliente HTTP mínimo sobre `httpx.Client` con inyección opcional de `transport`."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
        api_style: ApiStyle = "chat_completions",
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.api_style = api_style
        self.timeout = timeout
        self._transport = transport
        raise NotImplementedError("TODO: Implementa MinimalModelClient.__init__ en starter.py")

    def complete(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        max_tokens: int = 256,
        temperature: float = 0.0,
    ) -> ModelResponse:
        """Envía `messages` vía `httpx.Client` y retorna un `ModelResponse` normalizado."""
        raise NotImplementedError("TODO: Implementa MinimalModelClient.complete en starter.py")


def call_model(
    messages: Sequence[Mapping[str, str]],
    *,
    api_key: str,
    model: str = "gpt-4o-mini",
    base_url: str = "https://api.openai.com/v1",
    api_style: ApiStyle = "chat_completions",
    max_tokens: int = 256,
    temperature: float = 0.0,
    timeout: float = 30.0,
    transport: httpx.BaseTransport | None = None,
) -> ModelResponse:
    """Función de conveniencia que instancia `MinimalModelClient` y llama a `.complete(...)`."""
    raise NotImplementedError("TODO: Implementa call_model en starter.py")
