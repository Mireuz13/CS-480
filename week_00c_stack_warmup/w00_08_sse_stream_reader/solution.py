"""Solución de referencia para w00_08: Lector de Streams SSE con httpx."""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import httpx


@dataclass(frozen=True, slots=True)
class SSEStreamResult:
    """Resultado acumulado tras consumir un stream Server-Sent Events."""

    full_text: str
    events: list[dict[str, Any]]
    finish_reason: str | None = None
    done_received: bool = False


def parse_sse_data_line(line: str) -> dict[str, Any] | Literal["[DONE]"] | None:
    """Parsea una línea individual de un stream SSE."""
    clean_line = line.rstrip("\r\n")
    if not clean_line or clean_line.startswith(":"):
        return None
    if not clean_line.startswith("data:"):
        return None

    raw_payload = clean_line[5:].strip()
    if not raw_payload:
        return None
    if raw_payload == "[DONE]":
        return "[DONE]"

    try:
        parsed = json.loads(raw_payload)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON in SSE data line: {raw_payload!r}") from exc

    if not isinstance(parsed, dict):
        raise ValueError(f"SSE JSON payload must be an object, got {type(parsed).__name__}")
    return parsed


def extract_delta_text(event: dict[str, Any]) -> str:
    """Extrae el texto incremental (`delta`) de un evento SSE parseado."""
    choices = event.get("choices")
    if isinstance(choices, list) and choices:
        first_choice = choices[0]
        if isinstance(first_choice, dict):
            delta = first_choice.get("delta")
            if isinstance(delta, dict):
                content = delta.get("content")
                if isinstance(content, str):
                    return content

    delta_field = event.get("delta")
    if isinstance(delta_field, dict):
        text = delta_field.get("text")
        if isinstance(text, str):
            return text
    elif isinstance(delta_field, str):
        return delta_field

    direct_text = event.get("text")
    if isinstance(direct_text, str):
        return direct_text

    return ""


def _extract_finish_reason(event: dict[str, Any]) -> str | None:
    """Extrae `finish_reason` o `stop_reason` si está presente en el evento."""
    choices = event.get("choices")
    if isinstance(choices, list) and choices:
        first_choice = choices[0]
        if isinstance(first_choice, dict):
            reason = first_choice.get("finish_reason")
            if isinstance(reason, str) and reason:
                return reason

    for key in ("finish_reason", "stop_reason"):
        val = event.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def read_sse_stream(
    url: str,
    *,
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
    transport: httpx.BaseTransport | None = None,
    on_text: Callable[[str], None] | None = None,
) -> SSEStreamResult:
    """Consume un stream SSE HTTP usando `httpx.Client.stream()` y acumula el resultado."""
    method = "POST" if payload is not None else "GET"
    text_parts: list[str] = []
    events: list[dict[str, Any]] = []
    finish_reason: str | None = None
    done_received = False

    with httpx.Client(transport=transport, timeout=timeout) as client:
        with client.stream(method, url, json=payload, headers=headers) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                parsed = parse_sse_data_line(line)
                if parsed is None:
                    continue
                if parsed == "[DONE]":
                    done_received = True
                    break

                events.append(parsed)
                reason = _extract_finish_reason(parsed)
                if reason is not None:
                    finish_reason = reason

                delta = extract_delta_text(parsed)
                if delta:
                    text_parts.append(delta)
                    if on_text is not None:
                        on_text(delta)

    return SSEStreamResult(
        full_text="".join(text_parts),
        events=events,
        finish_reason=finish_reason,
        done_received=done_received,
    )
