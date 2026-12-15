"""Solución de referencia para #65: Assemble a Reply From a Stream."""
from __future__ import annotations

import codecs
import json
from collections.abc import AsyncIterable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any


class StreamAssemblyError(ValueError):
    """Error de protocolo o payload inválido al ensamblar un stream SSE."""


class StreamTruncatedError(StreamAssemblyError):
    """El stream finalizó prematuramente sin evento terminal `[DONE]` o con datos cortados."""


@dataclass(frozen=True, slots=True)
class ToolCallDelta:
    """Fragmento incremental de un `tool_call` identificado por `index`."""

    index: int
    id: str | None = None
    name: str | None = None
    arguments_delta: str = ""
    type: str | None = None


@dataclass(frozen=True, slots=True)
class ToolCall:
    """Llamada a herramienta ya ensamblada a partir de sus deltas."""

    index: int
    id: str
    name: str
    arguments: str
    type: str = "function"

    def parsed_arguments(self) -> dict[str, Any]:
        """Parsea `arguments` como JSON `dict`; retorna `{}` si está vacío."""
        if not self.arguments.strip():
            return {}
        try:
            loaded = json.loads(self.arguments)
        except json.JSONDecodeError as exc:
            raise StreamAssemblyError(f"Invalid JSON in tool call arguments: {exc}") from exc
        if not isinstance(loaded, dict):
            raise StreamAssemblyError("ToolCall arguments JSON must decode to a dict.")
        return loaded


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Contadores finales de tokens reportados en el stream."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0


@dataclass(frozen=True, slots=True)
class SSEChunk:
    """Representación estructurada de un evento `data:` dentro del stream SSE."""

    content_delta: str = ""
    tool_call_deltas: tuple[ToolCallDelta, ...] = ()
    finish_reason: str | None = None
    usage: TokenUsage | None = None
    is_done: bool = False


@dataclass(frozen=True, slots=True)
class AssembledReply:
    """Respuesta completa ensamblada tras finalizar el stream."""

    content: str
    tool_calls: tuple[ToolCall, ...]
    finish_reason: str | None
    usage: TokenUsage | None
    chunk_count: int = 0


@dataclass(slots=True)
class _ToolCallAccumulator:
    index: int
    id: str = ""
    type: str = "function"
    name_parts: list[str] = field(default_factory=list)
    arg_parts: list[str] = field(default_factory=list)


def _as_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return int(value)


def _parse_usage(raw_usage: Any) -> TokenUsage | None:
    if not isinstance(raw_usage, Mapping):
        return None
    prompt_tokens = _as_int(raw_usage.get("prompt_tokens"), 0)
    completion_tokens = _as_int(raw_usage.get("completion_tokens"), 0)
    total_tokens = _as_int(raw_usage.get("total_tokens"), prompt_tokens + completion_tokens)

    cached_tokens = _as_int(raw_usage.get("cached_tokens"), -1)
    if cached_tokens < 0:
        prompt_details = raw_usage.get("prompt_tokens_details")
        cached_tokens = (
            _as_int(prompt_details.get("cached_tokens"), 0)
            if isinstance(prompt_details, Mapping)
            else 0
        )

    reasoning_tokens = _as_int(raw_usage.get("reasoning_tokens"), -1)
    if reasoning_tokens < 0:
        completion_details = raw_usage.get("completion_tokens_details")
        reasoning_tokens = (
            _as_int(completion_details.get("reasoning_tokens"), 0)
            if isinstance(completion_details, Mapping)
            else 0
        )

    return TokenUsage(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        cached_tokens=cached_tokens,
        reasoning_tokens=reasoning_tokens,
    )


def parse_sse_chunk(data_payload: str) -> SSEChunk:
    """Convierte el payload de un evento `data:` en un `SSEChunk` estructurado."""
    if not isinstance(data_payload, str):
        raise TypeError(f"data_payload must be str, got {type(data_payload).__name__}")
    stripped = data_payload.strip()
    if stripped == "[DONE]":
        return SSEChunk(is_done=True)
    if not stripped:
        raise StreamAssemblyError("Empty SSE data payload.")

    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise StreamAssemblyError(f"Malformed JSON in SSE data payload: {exc}") from exc

    if not isinstance(payload, dict):
        raise StreamAssemblyError("SSE data payload JSON must be an object.")

    if payload.get("error") is not None:
        raise StreamAssemblyError(f"Stream error event received: {payload['error']}")

    usage = _parse_usage(payload.get("usage"))
    choices = payload.get("choices")
    if choices is None:
        choices = []
    if not isinstance(choices, list):
        raise StreamAssemblyError("SSE payload 'choices' must be a list.")

    content_delta = ""
    finish_reason: str | None = None
    tool_deltas: list[ToolCallDelta] = []

    if choices:
        first_choice = choices[0]
        if not isinstance(first_choice, Mapping):
            raise StreamAssemblyError("SSE choice entry must be an object.")
        raw_finish = first_choice.get("finish_reason")
        if raw_finish is not None:
            finish_reason = str(raw_finish)

        delta = first_choice.get("delta")
        if isinstance(delta, Mapping):
            raw_content = delta.get("content")
            if isinstance(raw_content, str):
                content_delta = raw_content

            raw_tcs = delta.get("tool_calls")
            if isinstance(raw_tcs, list):
                for item in raw_tcs:
                    if not isinstance(item, Mapping):
                        raise StreamAssemblyError("tool_call delta must be an object.")
                    raw_index = item.get("index")
                    if isinstance(raw_index, bool) or not isinstance(raw_index, int) or raw_index < 0:
                        raise StreamAssemblyError(f"Invalid tool_call index: {raw_index!r}")
                    raw_id = item.get("id")
                    raw_type = item.get("type")
                    fn = item.get("function")
                    fn_name: str | None = None
                    fn_args = ""
                    if isinstance(fn, Mapping):
                        if isinstance(fn.get("name"), str):
                            fn_name = fn["name"]
                        if isinstance(fn.get("arguments"), str):
                            fn_args = fn["arguments"]
                    tool_deltas.append(
                        ToolCallDelta(
                            index=raw_index,
                            id=str(raw_id) if isinstance(raw_id, str) else None,
                            name=fn_name,
                            arguments_delta=fn_args,
                            type=str(raw_type) if isinstance(raw_type, str) else None,
                        )
                    )

    return SSEChunk(
        content_delta=content_delta,
        tool_call_deltas=tuple(tool_deltas),
        finish_reason=finish_reason,
        usage=usage,
        is_done=False,
    )


class StreamAssembler:
    """Ensamblador incremental de streams SSE en `bytes`, `str` o `SSEChunk`."""

    def __init__(self) -> None:
        self._utf8_decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")
        self._line_buf: str = ""
        self._pending_cr: bool = False
        self._data_lines: list[str] = []
        self._content_parts: list[str] = []
        self._tool_calls: dict[int, _ToolCallAccumulator] = {}
        self._finish_reason: str | None = None
        self._usage: TokenUsage | None = None
        self._chunk_count: int = 0
        self._done: bool = False

    @property
    def is_done(self) -> bool:
        """Indica si ya se recibió el evento terminal `[DONE]`."""
        return self._done

    def _apply_chunk(self, parsed: SSEChunk) -> None:
        if parsed.is_done:
            self._done = True
            return
        self._chunk_count += 1
        if parsed.content_delta:
            self._content_parts.append(parsed.content_delta)
        for delta in parsed.tool_call_deltas:
            acc = self._tool_calls.get(delta.index)
            if acc is None:
                acc = _ToolCallAccumulator(index=delta.index)
                self._tool_calls[delta.index] = acc
            if delta.id is not None:
                acc.id = delta.id
            if delta.type is not None:
                acc.type = delta.type
            if delta.name is not None:
                acc.name_parts.append(delta.name)
            if delta.arguments_delta:
                acc.arg_parts.append(delta.arguments_delta)
        if parsed.finish_reason is not None:
            self._finish_reason = parsed.finish_reason
        if parsed.usage is not None:
            self._usage = parsed.usage

    def _process_line(self, line: str) -> SSEChunk | None:
        if line == "":
            if not self._data_lines:
                return None
            payload = "\n".join(self._data_lines)
            self._data_lines.clear()
            parsed = parse_sse_chunk(payload)
            self._apply_chunk(parsed)
            return parsed

        if line.startswith(":"):
            return None

        if ":" in line:
            field_name, raw_value = line.split(":", 1)
            value = raw_value[1:] if raw_value.startswith(" ") else raw_value
        else:
            field_name, value = line, ""

        if field_name == "data":
            self._data_lines.append(value)
        return None

    def _consume_text(self, text: str) -> list[SSEChunk]:
        emitted: list[SSEChunk] = []
        idx = 0
        if self._pending_cr:
            self._pending_cr = False
            if text.startswith("\n"):
                idx = 1

        length = len(text)
        while idx < length:
            ch = text[idx]
            if ch == "\n":
                line = self._line_buf
                self._line_buf = ""
                parsed = self._process_line(line)
                if parsed is not None:
                    emitted.append(parsed)
                idx += 1
            elif ch == "\r":
                line = self._line_buf
                self._line_buf = ""
                parsed = self._process_line(line)
                if parsed is not None:
                    emitted.append(parsed)
                if idx + 1 < length:
                    if text[idx + 1] == "\n":
                        idx += 2
                    else:
                        idx += 1
                else:
                    self._pending_cr = True
                    idx += 1
            else:
                self._line_buf += ch
                idx += 1
        return emitted

    def feed(self, chunk: bytes | str | SSEChunk) -> list[SSEChunk]:
        """Procesa un fragmento del stream y retorna los `SSEChunk` completados en él."""
        if isinstance(chunk, SSEChunk):
            self._apply_chunk(chunk)
            return [chunk]

        if isinstance(chunk, (bytes, bytearray)):
            try:
                text = self._utf8_decoder.decode(bytes(chunk), final=False)
            except UnicodeDecodeError as exc:
                raise StreamAssemblyError(f"Invalid UTF-8 bytes in SSE stream: {exc}") from exc
        elif isinstance(chunk, str):
            text = chunk
        else:
            raise TypeError(f"Unsupported stream chunk type: {type(chunk).__name__}")

        if not text:
            return []
        return self._consume_text(text)

    def snapshot(self) -> AssembledReply:
        """Devuelve la vista ensamblada hasta el momento actual sin exigir `[DONE]`."""
        assembled_tools = tuple(
            ToolCall(
                index=idx,
                id=acc.id,
                name="".join(acc.name_parts),
                arguments="".join(acc.arg_parts),
                type=acc.type,
            )
            for idx, acc in sorted(self._tool_calls.items())
        )
        return AssembledReply(
            content="".join(self._content_parts),
            tool_calls=assembled_tools,
            finish_reason=self._finish_reason,
            usage=self._usage,
            chunk_count=self._chunk_count,
        )

    def finalize(self) -> AssembledReply:
        """Valida fin limpio en `[DONE]` sin truncamientos y retorna el `AssembledReply` final."""
        try:
            trailing = self._utf8_decoder.decode(b"", final=True)
        except UnicodeDecodeError as exc:
            raise StreamTruncatedError(
                f"Stream truncated mid-UTF-8 sequence at EOF: {exc}"
            ) from exc

        if trailing:
            self._consume_text(trailing)

        if self._line_buf or self._data_lines:
            raise StreamTruncatedError(
                "Stream ended with unterminated SSE line or event data before EOF."
            )

        if not self._done:
            raise StreamTruncatedError(
                "Stream truncated unexpectedly before receiving terminal [DONE] event."
            )

        return self.snapshot()


def assemble_stream_reply(chunks: Iterable[bytes | str | SSEChunk]) -> AssembledReply:
    """Ensambla de extremo a extremo un iterable síncrono de fragmentos SSE."""
    assembler = StreamAssembler()
    for chunk in chunks:
        assembler.feed(chunk)
    return assembler.finalize()


async def async_assemble_stream_reply(
    chunks: AsyncIterable[bytes | str | SSEChunk],
) -> AssembledReply:
    """Ensambla de extremo a extremo un iterable asíncrono de fragmentos SSE."""
    assembler = StreamAssembler()
    async for chunk in chunks:
        assembler.feed(chunk)
    return assembler.finalize()
