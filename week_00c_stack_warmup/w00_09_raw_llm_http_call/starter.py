"""w00_09: Petición HTTP Cruda a una API LLM (w00_09_raw_llm_http_call).

Semana: week_00c_stack_warmup
Modo: implement | Stack: httpx (live+mock) | Dificultad: warmup

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_09_raw_llm_http_call/test_solution.py -v -m "not live"
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import httpx

ProviderName = Literal["openai", "anthropic"]


@dataclass(frozen=True, slots=True)
class RawLLMReply:
    """Respuesta normalizada de una llamada HTTP cruda a un proveedor LLM."""

    content: str
    stop_reason: str
    input_tokens: int
    output_tokens: int


def build_openai_chat_request(
    model: str,
    prompt: str,
    *,
    system_prompt: str | None = None,
    max_tokens: int = 256,
    temperature: float = 0.0,
) -> dict[str, Any]:
    """Construye el payload JSON para `/v1/chat/completions` de OpenAI.

    Reglas:
    - Valida que `model.strip()` y `prompt.strip()` no estén vacíos y `max_tokens > 0`
      (de lo contrario lanza `ValueError`).
    - Si `system_prompt` es provisto y no está vacío, agrega primero
      `{"role": "system", "content": system_prompt}` a `messages`.
    - Siempre incluye `{"role": "user", "content": prompt}` al final de `messages`.

    Args:
        model: Identificador del modelo (ej. `"gpt-4o-mini"`).
        prompt: Prompt del usuario.
        system_prompt: Instrucción de sistema opcional.
        max_tokens: Límite máximo de tokens de salida (> 0).
        temperature: Temperatura de muestreo.

    Returns:
        Diccionario listo para serializarse como JSON en el cuerpo del `POST`.
    """
    raise NotImplementedError("TODO: Implementa build_openai_chat_request en starter.py")


def parse_raw_llm_response(
    payload: dict[str, Any],
    *,
    provider: ProviderName = "openai",
) -> RawLLMReply:
    """Extrae `content`, `stop_reason` y conteo de tokens desde la respuesta JSON cruda.

    Formatos soportados:
    - `"openai"`:
      - `choices[0]["message"]["content"]` (si es `None`, usa `""`; si falta `choices` o
        está vacío, lanza `ValueError`).
      - `stop_reason` desde `choices[0].get("finish_reason")` (fallback `"unknown"`).
      - `input_tokens` = `usage.get("prompt_tokens", 0)`,
        `output_tokens` = `usage.get("completion_tokens", 0)`.
    - `"anthropic"`:
      - `content` debe ser una `list` de bloques; concatena `block["text"]` de los bloques
        donde `block.get("type") == "text"` (si `content` no es `list`, lanza `ValueError`).
      - `stop_reason` desde `payload.get("stop_reason")` (fallback `"unknown"`).
      - `input_tokens` = `usage.get("input_tokens", 0)`,
        `output_tokens` = `usage.get("output_tokens", 0)`.

    Args:
        payload: Diccionario JSON devuelto por el endpoint del proveedor.
        provider: `"openai"` o `"anthropic"`.

    Returns:
        `RawLLMReply` con texto, razón de parada y uso de tokens.

    Raises:
        ValueError: Si el proveedor no es soportado o el JSON no tiene la estructura esperada.
    """
    raise NotImplementedError("TODO: Implementa parse_raw_llm_response en starter.py")


def call_llm_raw(
    prompt: str,
    *,
    api_key: str,
    model: str = "gpt-4o-mini",
    provider: ProviderName = "openai",
    system_prompt: str | None = None,
    base_url: str | None = None,
    max_tokens: int = 256,
    temperature: float = 0.0,
    timeout: float = 30.0,
    transport: httpx.BaseTransport | None = None,
) -> RawLLMReply:
    """Ejecuta un `POST` HTTP crudo sin SDK contra OpenAI o Anthropic.

    Reglas:
    - Valida que `api_key.strip()` no esté vacío (`ValueError`).
    - Usa `httpx.Client(transport=transport, timeout=timeout)`.
    - Si `provider == "openai"`:
      - URL: `{base_url or "https://api.openai.com/v1"}/chat/completions`
      - Cabeceras: `Authorization: Bearer {api_key}`, `Content-Type: application/json`
      - Cuerpo: generado con `build_openai_chat_request(...)`.
    - Si `provider == "anthropic"`:
      - URL: `{base_url or "https://api.anthropic.com/v1"}/messages`
      - Cabeceras: `x-api-key: {api_key}`, `anthropic-version: 2023-06-01`,
        `Content-Type: application/json`
      - Cuerpo: `model`, `max_tokens`, `temperature`, `messages: [{"role": "user", "content": prompt}]`
        (y `"system": system_prompt` si `system_prompt` no es `None` ni vacío).
    - Llama a `response.raise_for_status()` y decodifica JSON (`ValueError` si no es JSON objeto).
    - Devuelve `parse_raw_llm_response(data, provider=provider)`.

    Args:
        prompt: Mensaje de usuario para el modelo.
        api_key: Credencial API del proveedor.
        model: Nombre del modelo.
        provider: `"openai"` o `"anthropic"`.
        system_prompt: Instrucción de sistema opcional.
        base_url: URL base alternativa sin barra final requerida.
        max_tokens: Tope de tokens generados.
        temperature: Temperatura de muestreo.
        timeout: Timeout HTTP en segundos.
        transport: Transporte inyectable (`httpx.MockTransport` en tests offline).

    Returns:
        `RawLLMReply` normalizado.
    """
    raise NotImplementedError("TODO: Implementa call_llm_raw en starter.py")
