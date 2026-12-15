"""Solución de referencia para #60: Make Your First Model Call."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import httpx

ApiStyle = Literal["chat_completions", "responses"]
_ALLOWED_ROLES = frozenset({"system", "developer", "user", "assistant"})
_ALLOWED_STYLES = frozenset({"chat_completions", "responses"})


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


def _validate_messages(messages: Sequence[Mapping[str, str]]) -> list[dict[str, str]]:
    if isinstance(messages, (str, bytes)) or not messages:
        raise ValueError("`messages` must be a non-empty sequence of message mappings.")

    normalized: list[dict[str, str]] = []
    for idx, msg in enumerate(messages):
        if not isinstance(msg, Mapping):
            raise ValueError(f"Message at index {idx} must be a mapping.")
        role = msg.get("role")
        content = msg.get("content")
        if not isinstance(role, str) or role not in _ALLOWED_ROLES:
            raise ValueError(
                f"Message at index {idx} has invalid role {role!r}; "
                f"expected one of {sorted(_ALLOWED_ROLES)}."
            )
        if not isinstance(content, str):
            raise ValueError(f"Message at index {idx} must have a string `content`.")
        normalized.append({"role": role, "content": content})
    return normalized


def build_request_payload(
    messages: Sequence[Mapping[str, str]],
    *,
    model: str,
    api_style: ApiStyle = "chat_completions",
    max_tokens: int = 256,
    temperature: float = 0.0,
) -> dict[str, Any]:
    """Construye y valida el payload JSON para `/chat/completions` o `/responses`."""
    if not isinstance(model, str) or not model.strip():
        raise ValueError("`model` must be a non-empty string.")
    if api_style not in _ALLOWED_STYLES:
        raise ValueError(f"Unsupported api_style: {api_style!r}.")
    if isinstance(max_tokens, bool) or max_tokens <= 0:
        raise ValueError("`max_tokens` must be a positive integer.")
    if isinstance(temperature, bool) or not (0.0 <= float(temperature) <= 2.0):
        raise ValueError("`temperature` must be between 0.0 and 2.0.")

    normalized = _validate_messages(messages)

    if api_style == "chat_completions":
        return {
            "model": model.strip(),
            "messages": normalized,
            "max_tokens": max_tokens,
            "temperature": float(temperature),
        }

    system_parts = [m["content"] for m in normalized if m["role"] in {"system", "developer"}]
    input_items = [m for m in normalized if m["role"] not in {"system", "developer"}]
    if not input_items:
        raise ValueError("`responses` payload requires at least one non-system message in `input`.")

    payload: dict[str, Any] = {
        "model": model.strip(),
        "input": input_items,
        "max_output_tokens": max_tokens,
        "temperature": float(temperature),
    }
    if system_parts:
        payload["instructions"] = "\n\n".join(system_parts)
    return payload


def _extract_chat_content(raw_content: Any) -> str:
    if raw_content is None:
        return ""
    if isinstance(raw_content, str):
        return raw_content
    if isinstance(raw_content, list):
        parts: list[str] = []
        for part in raw_content:
            if isinstance(part, Mapping) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        return "".join(parts)
    raise ModelAPIError("Chat completion `message.content` must be a string, list, or null.")


def _extract_responses_content(payload: Mapping[str, Any]) -> str:
    direct = payload.get("output_text")
    if isinstance(direct, str):
        return direct

    output = payload.get("output")
    if not isinstance(output, list):
        raise ModelAPIError("Responses payload must include `output_text` or an `output` list.")

    chunks: list[str] = []
    for item in output:
        if not isinstance(item, Mapping):
            continue
        if item.get("type") != "message":
            continue
        content_blocks = item.get("content")
        if not isinstance(content_blocks, list):
            continue
        for block in content_blocks:
            if (
                isinstance(block, Mapping)
                and block.get("type") in {"output_text", "text"}
                and isinstance(block.get("text"), str)
            ):
                chunks.append(block["text"])
    return "".join(chunks)


def _safe_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value


def parse_api_response(
    payload: Mapping[str, Any],
    *,
    api_style: ApiStyle = "chat_completions",
) -> ModelResponse:
    """Extrae `content`, `stop_reason`, `input_tokens`, `output_tokens` y `model`."""
    if not isinstance(payload, Mapping):
        raise ModelAPIError("API response payload must be a JSON object.")
    if api_style not in _ALLOWED_STYLES:
        raise ValueError(f"Unsupported api_style: {api_style!r}.")

    usage_raw = payload.get("usage")
    usage = usage_raw if isinstance(usage_raw, Mapping) else {}
    model_name = payload.get("model")
    model_str = model_name if isinstance(model_name, str) else ""

    if api_style == "chat_completions":
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ModelAPIError("Chat completions payload must contain a non-empty `choices` list.")
        first = choices[0]
        if not isinstance(first, Mapping):
            raise ModelAPIError("First entry in `choices` must be an object.")
        message = first.get("message")
        if not isinstance(message, Mapping):
            raise ModelAPIError("Chat completion choice must contain a `message` object.")

        content = _extract_chat_content(message.get("content"))
        raw_reason = first.get("finish_reason")
        stop_reason = raw_reason if isinstance(raw_reason, str) and raw_reason else "unknown"
        input_tokens = _safe_int(
            usage.get("prompt_tokens", usage.get("input_tokens", 0)),
        )
        output_tokens = _safe_int(
            usage.get("completion_tokens", usage.get("output_tokens", 0)),
        )
        return ModelResponse(
            content=content,
            stop_reason=stop_reason,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            model=model_str,
        )

    content = _extract_responses_content(payload)
    status = payload.get("status")
    if status == "completed":
        stop_reason = "stop"
    elif status == "incomplete":
        details = payload.get("incomplete_details")
        reason = details.get("reason") if isinstance(details, Mapping) else None
        stop_reason = reason if isinstance(reason, str) and reason else "incomplete"
    else:
        stop_reason = str(status) if isinstance(status, str) and status else "unknown"

    input_tokens = _safe_int(usage.get("input_tokens", usage.get("prompt_tokens", 0)))
    output_tokens = _safe_int(usage.get("output_tokens", usage.get("completion_tokens", 0)))
    return ModelResponse(
        content=content,
        stop_reason=stop_reason,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        model=model_str,
    )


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
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("`api_key` must be a non-empty string.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("`model` must be a non-empty string.")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("`base_url` must be a non-empty string.")
        if api_style not in _ALLOWED_STYLES:
            raise ValueError(f"Unsupported api_style: {api_style!r}.")
        if isinstance(timeout, bool) or timeout <= 0.0:
            raise ValueError("`timeout` must be greater than 0.")

        self.api_key = api_key.strip()
        self.model = model.strip()
        self.base_url = base_url.rstrip("/")
        self.api_style: ApiStyle = api_style
        self.timeout = float(timeout)
        self._transport = transport

    def complete(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        max_tokens: int = 256,
        temperature: float = 0.0,
    ) -> ModelResponse:
        """Envía `messages` vía `httpx.Client` y retorna un `ModelResponse` normalizado."""
        payload = build_request_payload(
            messages,
            model=self.model,
            api_style=self.api_style,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        endpoint = "chat/completions" if self.api_style == "chat_completions" else "responses"
        url = f"{self.base_url}/{endpoint}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            with httpx.Client(transport=self._transport, timeout=self.timeout) as client:
                response = client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise ModelAPIError(f"HTTP request failed: {exc}") from exc

        if response.status_code >= 400:
            raise ModelAPIError(
                f"Model API returned HTTP {response.status_code}.",
                status_code=response.status_code,
                response_body=response.text,
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise ModelAPIError(
                "Model API did not return valid JSON.",
                status_code=response.status_code,
                response_body=response.text,
            ) from exc

        if not isinstance(data, Mapping):
            raise ModelAPIError(
                "Model API JSON response must be an object.",
                status_code=response.status_code,
                response_body=response.text,
            )

        return parse_api_response(data, api_style=self.api_style)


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
    client = MinimalModelClient(
        api_key=api_key,
        model=model,
        base_url=base_url,
        api_style=api_style,
        timeout=timeout,
        transport=transport,
    )
    return client.complete(messages, max_tokens=max_tokens, temperature=temperature)
