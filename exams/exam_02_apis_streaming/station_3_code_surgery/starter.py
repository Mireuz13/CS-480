"""Estación 3 — Cirugía de código (exam_02_apis_streaming).

Repara `assemble_sse_stream` para cumplir todo el contrato y pasar:
    uv run pytest exams/exam_02_apis_streaming/station_3_code_surgery/test_surgery.py -v
"""
from __future__ import annotations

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


def assemble_sse_stream(chunks: Iterable[bytes]) -> StreamAssembly:
    """Ensambla texto, tool calls, finish_reason y usage desde chunks SSE crudos.

    TODO (Cirugía de 15 min):
    Esta versión heredada aprueba casos ASCII de 1 evento por chunk, pero falla
    silenciosamente o lanza errores ante chunks TCP partidos, UTF-8 multi-byte
    dividido, eventos `data:` sin espacio o multilínea, chunks `usage` con
    `choices: []`, tool calls fuera de orden o con `name` repetido, y chunks
    posteriores a `[DONE]`.
    """
    text_parts: list[str] = []
    calls_by_index: dict[int, dict[str, str]] = {}
    finish_reason: str | None = None
    prompt_tokens = 0
    completion_tokens = 0
    done_seen = False

    for raw_chunk in chunks:
        decoded = raw_chunk.decode("utf-8", errors="ignore")
        for line in decoded.splitlines():
            if not line.startswith("data: "):
                continue
            payload = line[6:]
            if payload == "[DONE]":
                done_seen = True
                break
            try:
                event = json.loads(payload)
            except json.JSONDecodeError:
                continue

            choice = event["choices"][0]
            if usage := event.get("usage"):
                if usage.get("prompt_tokens") is not None:
                    prompt_tokens = int(usage["prompt_tokens"])
                if usage.get("completion_tokens") is not None:
                    completion_tokens = int(usage["completion_tokens"])
            if choice.get("finish_reason") is not None:
                finish_reason = str(choice["finish_reason"])
            delta = choice.get("delta") or {}
            if content := delta.get("content"):
                text_parts.append(str(content))
            for tc in delta.get("tool_calls") or []:
                idx = int(tc["index"])
                slot = calls_by_index.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                if tc.get("id"):
                    slot["id"] = str(tc["id"])
                fn = tc.get("function") or {}
                if fn.get("name"):
                    slot["name"] += str(fn["name"])
                if fn.get("arguments"):
                    slot["arguments"] += str(fn["arguments"])

    ordered = tuple(
        ToolCallAssembly(
            index=idx,
            call_id=calls_by_index[idx]["id"],
            name=calls_by_index[idx]["name"],
            arguments_json=calls_by_index[idx]["arguments"],
        )
        for idx in calls_by_index
    )
    return StreamAssembly(
        text="".join(text_parts),
        tool_calls=ordered,
        finish_reason=finish_reason,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        done_seen=done_seen,
    )
