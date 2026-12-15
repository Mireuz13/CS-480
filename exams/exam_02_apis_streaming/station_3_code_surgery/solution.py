"""Solución de referencia para Estación 3 — Cirugía de Código (exam_02_apis_streaming)."""
from __future__ import annotations

import codecs
import json
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ToolCallAssembly:
    """Llamada a herramienta reconstruida a partir de deltas SSE."""

    index: int
    call_id: str
    name: str
    arguments_json: str


@dataclass(frozen=True, slots=True)
class StreamAssembly:
    """Resultado consolidado tras ensamblar un stream SSE completo."""

    text: str
    tool_calls: tuple[ToolCallAssembly, ...]
    finish_reason: str | None
    prompt_tokens: int
    completion_tokens: int
    done_seen: bool


def _extract_sse_data(block: str) -> str | None:
    """Extrae y une líneas `data:` de un bloque SSE, ignorando comentarios y metadatos."""
    data_lines: list[str] = []
    for line in block.split("\n"):
        if line.startswith("data:"):
            payload = line[5:]
            data_lines.append(payload[1:] if payload.startswith(" ") else payload)
    return "\n".join(data_lines) if data_lines else None


def assemble_sse_stream(chunks: Iterable[bytes]) -> StreamAssembly:
    """Ensambla texto, tool calls, finish_reason y usage desde chunks SSE crudos."""
    decoder = codecs.getincrementaldecoder("utf-8")("strict")
    buffer = ""
    text_parts: list[str] = []
    calls_by_index: dict[int, dict[str, str]] = {}
    finish_reason: str | None = None
    prompt_tokens = 0
    completion_tokens = 0
    done_seen = False

    for raw_chunk in chunks:
        # Normalizamos tras concatenar para unir secuencias \r + \n partidas entre chunks.
        buffer = (buffer + decoder.decode(raw_chunk, final=False)).replace("\r\n", "\n")
        while "\n\n" in buffer:
            block, buffer = buffer.split("\n\n", 1)
            raw_data = _extract_sse_data(block)
            if raw_data is None:
                continue
            if raw_data.strip() == "[DONE]":
                done_seen = True
                break

            event = json.loads(raw_data)
            if usage := event.get("usage"):
                if usage.get("prompt_tokens") is not None:
                    prompt_tokens = int(usage["prompt_tokens"])
                if usage.get("completion_tokens") is not None:
                    completion_tokens = int(usage["completion_tokens"])

            choices = event.get("choices") or []
            if not choices:
                continue

            choice = choices[0]
            if choice.get("finish_reason") is not None:
                finish_reason = str(choice["finish_reason"])

            delta = choice.get("delta") or {}
            if content := delta.get("content"):
                text_parts.append(str(content))

            for tc in delta.get("tool_calls") or []:
                idx = int(tc["index"])
                slot = calls_by_index.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                if tc.get("id") and not slot["id"]:
                    slot["id"] = str(tc["id"])
                fn = tc.get("function") or {}
                if fn.get("name") and not slot["name"]:
                    slot["name"] = str(fn["name"])
                if fn.get("arguments"):
                    slot["arguments"] += str(fn["arguments"])
        if done_seen:
            break

    ordered = tuple(
        ToolCallAssembly(
            index=idx,
            call_id=calls_by_index[idx]["id"],
            name=calls_by_index[idx]["name"],
            arguments_json=calls_by_index[idx]["arguments"],
        )
        for idx in sorted(calls_by_index)
    )
    return StreamAssembly(
        text="".join(text_parts),
        tool_calls=ordered,
        finish_reason=finish_reason,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        done_seen=done_seen,
    )
