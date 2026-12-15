"""Solución de referencia para #01: Get the JSON Out of a Model's Reply."""
from __future__ import annotations

import json
import re
from typing import Any

_CLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*?</think\s*>", re.IGNORECASE | re.DOTALL)
_UNCLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*\Z", re.IGNORECASE | re.DOTALL)
_FENCED_BLOCK_RE = re.compile(r"```(?:json|JSON)?[ \t]*\r?\n?(.*?)```", re.DOTALL)


def strip_reasoning_blocks(text: str) -> str:
    """Elimina bloques `<think>...</think>` cerrados o truncados."""
    without_closed = _CLOSED_THINK_RE.sub("", text)
    return _UNCLOSED_THINK_RE.sub("", without_closed)


def _scan_first_json_container(candidate: str) -> dict[str, Any] | list[Any] | None:
    """Busca el primer `dict` o `list` JSON válido dentro de `candidate` usando `raw_decode`."""
    decoder = json.JSONDecoder()
    idx = 0
    length = len(candidate)

    while idx < length:
        char = candidate[idx]
        if char in ("{", "["):
            try:
                parsed, _ = decoder.raw_decode(candidate, idx)
                if isinstance(parsed, (dict, list)):
                    return parsed
            except json.JSONDecodeError:
                pass
        idx += 1
    return None


def extract_json_from_reply(reply: str) -> dict[str, Any] | list[Any]:
    """Extrae el primer `dict` o `list` JSON válido de la respuesta de un modelo."""
    if not isinstance(reply, str) or not reply.strip():
        raise ValueError("Model reply is empty or not a valid string.")

    cleaned = strip_reasoning_blocks(reply).strip()
    if not cleaned:
        raise ValueError("Model reply contained only reasoning blocks and no final JSON payload.")

    # 1. Intentar primero sobre bloques cercados Markdown (```json ... ``` o ``` ... ```)
    for match in _FENCED_BLOCK_RE.finditer(cleaned):
        block_body = match.group(1).strip()
        if not block_body:
            continue
        try:
            direct = json.loads(block_body)
            if isinstance(direct, (dict, list)):
                return direct
        except json.JSONDecodeError:
            found = _scan_first_json_container(block_body)
            if found is not None:
                return found

    # 2. Fallback: escanear el texto limpio completo
    found = _scan_first_json_container(cleaned)
    if found is not None:
        return found

    raise ValueError("No valid JSON object or array found in model reply.")
