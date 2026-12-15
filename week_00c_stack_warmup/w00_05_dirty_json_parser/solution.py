"""Solución de referencia para w00_05: Parser Defensivo de JSON Sucio."""
from __future__ import annotations

import json
import re
from typing import Any

_FENCE_RE = re.compile(r"```([a-zA-Z0-9_-]*)[ \t]*\r?\n?(.*?)```", re.DOTALL)


def _strip_non_json_fences(text: str) -> str:
    """Elimina bloques Markdown con etiqueta explícita distinta de `json`."""

    def _keep_or_drop(match: re.Match[str]) -> str:
        lang = match.group(1).strip().lower()
        return match.group(0) if lang in ("", "json") else ""

    return _FENCE_RE.sub(_keep_or_drop, text)


def _scan_containers(candidate: str) -> list[dict[str, Any] | list[Any]]:
    """Escanea `candidate` de izquierda a derecha extrayendo contenedores JSON sin duplicar anidados."""
    decoder = json.JSONDecoder()
    results: list[dict[str, Any] | list[Any]] = []
    idx = 0
    length = len(candidate)

    while idx < length:
        if candidate[idx] in ("{", "["):
            try:
                parsed, end_idx = decoder.raw_decode(candidate, idx)
                if isinstance(parsed, (dict, list)):
                    results.append(parsed)
                    idx = end_idx
                    continue
            except json.JSONDecodeError:
                pass
        idx += 1

    return results


def parse_dirty_json(raw_text: str) -> dict[str, Any] | list[Any]:
    """Extrae y parsea el primer `dict` o `list` JSON válido desde texto Markdown o prosa."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Input text is empty or not a string.")

    for match in _FENCE_RE.finditer(raw_text):
        lang = match.group(1).strip().lower()
        if lang not in ("", "json"):
            continue
        body = match.group(2).strip()
        if not body:
            continue
        try:
            direct = json.loads(body)
            if isinstance(direct, (dict, list)):
                return direct
        except json.JSONDecodeError:
            pass
        in_block = _scan_containers(body)
        if in_block:
            return in_block[0]

    cleaned = _strip_non_json_fences(raw_text)
    found = _scan_containers(cleaned)
    if found:
        return found[0]

    raise ValueError("No valid JSON object or array found in input text.")


def parse_all_dirty_json(raw_text: str) -> list[dict[str, Any] | list[Any]]:
    """Extrae en orden todos los `dict` o `list` JSON válidos encontrados en `raw_text`."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Input text is empty or not a string.")

    cleaned = _strip_non_json_fences(raw_text)
    results = _scan_containers(cleaned)
    if not results:
        raise ValueError("No valid JSON objects or arrays found in input text.")
    return results
