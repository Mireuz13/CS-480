"""Solución de referencia para w00_09: Petición HTTP Cruda a una API LLM."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import httpx

ProviderName = Literal["openai", "anthropic"]

_DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"
_DEFAULT_ANTHROPIC_BASE = "https://api.anthropic.com/v1"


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
    """Construye el payload JSON para `/v1/chat/completions` de OpenAI."""
    if not isinstance(model, str) or not model.strip():
        raise ValueError("`model` must be a non-empty string.")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("`prompt` must be a non-empty string.")
    if max_tokens <= 0:
        raise ValueError("`max_tokens` must be greater than 0.")

    messages: list[dict[str, str]] = []
    if system_prompt is not None and system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    return {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }


def _build_anthropic_messages_request(
    model: str,
    prompt: str,
    *,
    system_prompt: str | None,
    max_tokens: int,
    temperature: float,
) -> dict[str, Any]:
    """Construye el payload JSON para `/v1/messages` de Anthropic."""
    if not isinstance(model, str) or not model.strip():
        raise ValueError("`model` must be a non-empty string.")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("`prompt` must be a non-empty string.")
    if max_tokens <= 0:
        raise ValueError("`max_tokens` must be greater than 0.")

    body: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": [{"role": "user", "content": prompt}],
    }
    if system_prompt is not None and system_prompt.strip():
        body["system"] = system_prompt
    return body


def parse_raw_llm_response(
    payload: dict[str, Any],
    *,
    provider: ProviderName = "openai",
) -> RawLLMReply:
    """Extrae `content`, `stop_reason` y conteo de tokens desde la respuesta JSON cruda."""
    if not isinstance(payload, dict):
        raise ValueError("Response payload must be a JSON object.")

    usage = payload.get("usage")
    usage_dict = usage if isinstance(usage, dict) else {}

    if provider == "openai":
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError("OpenAI response must include a non-empty 'choices' list.")
        first = choices[0]
        if not isinstance(first, dict):
            raise ValueError("OpenAI choice entry must be an object.")
        message = first.get("message")
        if not isinstance(message, dict):
            raise ValueError("OpenAI choice must include a 'message' object.")
        raw_content = message.get("content")
        content = raw_content if isinstance(raw_content, str) else ""
        raw_reason = first.get("finish_reason")
        stop_reason = raw_reason if isinstance(raw_reason, str) and raw_reason else "unknown"
        return RawLLMReply(
            content=content,
            stop_reason=stop_reason,
            input_tokens=int(usage_dict.get("prompt_tokens", 0)),
            output_tokens=int(usage_dict.get("completion_tokens", 0)),
        )

    if provider == "anthropic":
        blocks = payload.get("content")
        if not isinstance(blocks, list):
            raise ValueError("Anthropic response must include a 'content' list.")
        text_parts = [
            block["text"]
            for block in blocks
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ]
        raw_reason = payload.get("stop_reason")
        stop_reason = raw_reason if isinstance(raw_reason, str) and raw_reason else "unknown"
        return RawLLMReply(
            content="".join(text_parts),
            stop_reason=stop_reason,
            input_tokens=int(usage_dict.get("input_tokens", 0)),
            output_tokens=int(usage_dict.get("output_tokens", 0)),
        )

    raise ValueError(f"Unsupported provider: {provider!r}")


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
    """Ejecuta un `POST` HTTP crudo sin SDK contra OpenAI o Anthropic."""
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("`api_key` must be a non-empty string.")

    if provider == "openai":
        root = (base_url or _DEFAULT_OPENAI_BASE).rstrip("/")
        url = f"{root}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        body = build_openai_chat_request(
            model=model,
            prompt=prompt,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )
    elif provider == "anthropic":
        root = (base_url or _DEFAULT_ANTHROPIC_BASE).rstrip("/")
        url = f"{root}/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        body = _build_anthropic_messages_request(
            model=model,
            prompt=prompt,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )
    else:
        raise ValueError(f"Unsupported provider: {provider!r}")

    with httpx.Client(transport=transport, timeout=timeout) as client:
        response = client.post(url, headers=headers, json=body)
        response.raise_for_status()

    try:
        data = response.json()
    except ValueError as exc:
        raise ValueError("LLM endpoint did not return valid JSON.") from exc

    if not isinstance(data, dict):
        raise ValueError("LLM JSON response must be an object.")

    return parse_raw_llm_response(data, provider=provider)
