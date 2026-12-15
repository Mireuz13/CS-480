"""Solución de referencia para #63: Handle the Reply That Got Cut Off."""
from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

DEFAULT_CONTINUATION_PROMPT = (
    "Your previous reply was cut off due to length. Continue seamlessly from the exact "
    "character where you stopped without repeating previous text."
)


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Contabilidad de tokens de una o varias llamadas al modelo."""

    input_tokens: int = 0
    output_tokens: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.input_tokens, bool) or self.input_tokens < 0:
            raise ValueError("`input_tokens` must be a non-negative integer.")
        if isinstance(self.output_tokens, bool) or self.output_tokens < 0:
            raise ValueError("`output_tokens` must be a non-negative integer.")

    @property
    def total_tokens(self) -> int:
        """Total combinado de tokens de entrada y salida."""
        return self.input_tokens + self.output_tokens

    def __add__(self, other: TokenUsage) -> TokenUsage:
        if not isinstance(other, TokenUsage):
            return NotImplemented
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
        )


@dataclass(frozen=True, slots=True)
class ModelChunk:
    """Fragmento de respuesta devuelto por una llamada individual al modelo."""

    content: str
    finish_reason: str
    usage: TokenUsage = field(default_factory=TokenUsage)


@dataclass(frozen=True, slots=True)
class ContinuedReply:
    """Respuesta ensamblada tras manejar cero o más continuaciones por truncamiento."""

    content: str
    finish_reason: str
    continuations: int
    total_calls: int
    was_truncated: bool
    usage: TokenUsage
    chunks: tuple[str, ...]


class ContinuationModelProtocol(Protocol):
    """Protocolo estructural mínimo para un modelo con `finish_reason` y `usage`."""

    def generate(self, messages: list[dict[str, str]]) -> ModelChunk:
        """Ejecuta una llamada y devuelve su `ModelChunk`."""
        ...


def _normalize_messages(messages: Sequence[Mapping[str, str]]) -> list[dict[str, str]]:
    if isinstance(messages, (str, bytes)) or not messages:
        raise ValueError("`messages` must be a non-empty sequence of message mappings.")

    normalized: list[dict[str, str]] = []
    for idx, msg in enumerate(messages):
        if not isinstance(msg, Mapping):
            raise ValueError(f"Message at index {idx} must be a mapping.")
        role = msg.get("role")
        content = msg.get("content")
        if not isinstance(role, str) or not role.strip():
            raise ValueError(f"Message at index {idx} must have a non-empty string `role`.")
        if not isinstance(content, str):
            raise ValueError(f"Message at index {idx} must have a string `content`.")
        normalized.append({"role": role, "content": content})
    return normalized


def find_boundary_overlap(
    existing: str,
    continuation: str,
    *,
    max_overlap: int | None = None,
) -> int:
    """Retorna el largo del mayor sufijo de `existing` que es prefijo de `continuation` en O(N)."""
    if max_overlap is not None and (isinstance(max_overlap, bool) or max_overlap < 0):
        raise ValueError("`max_overlap` must be a non-negative integer or None.")
    if not existing or not continuation or max_overlap == 0:
        return 0

    limit = min(len(existing), len(continuation))
    if max_overlap is not None:
        limit = min(limit, max_overlap)
    if limit == 0:
        return 0

    pattern = continuation[:limit]
    text = existing[-limit:]

    # Tabla de prefijos KMP sobre `pattern`
    lps = [0] * limit
    prefix_len = 0
    for idx in range(1, limit):
        while prefix_len > 0 and pattern[idx] != pattern[prefix_len]:
            prefix_len = lps[prefix_len - 1]
        if pattern[idx] == pattern[prefix_len]:
            prefix_len += 1
            lps[idx] = prefix_len

    # Transmisión de `text` (exactamente de largo `limit`) contra `pattern`
    matched = 0
    for ch in text:
        while matched > 0 and ch != pattern[matched]:
            matched = lps[matched - 1]
        if ch == pattern[matched]:
            matched += 1
    return matched


def merge_reply_chunks(
    existing: str,
    continuation: str,
    *,
    max_overlap: int = 200,
) -> tuple[str, str]:
    """Une `existing` y `continuation` eliminando el mayor solapamiento en la frontera."""
    overlap = find_boundary_overlap(existing, continuation, max_overlap=max_overlap)
    added_delta = continuation[overlap:]
    return existing + added_delta, added_delta


def complete_truncated_reply(
    model: ContinuationModelProtocol,
    messages: Sequence[Mapping[str, str]],
    *,
    max_continuations: int = 3,
    continuation_prompt: str = DEFAULT_CONTINUATION_PROMPT,
    max_overlap: int = 200,
) -> ContinuedReply:
    """Completa automáticamente respuestas cortadas cuando `finish_reason == "length"`."""
    if isinstance(max_continuations, bool) or max_continuations < 0:
        raise ValueError("`max_continuations` must be a non-negative integer.")
    if isinstance(max_overlap, bool) or max_overlap < 0:
        raise ValueError("`max_overlap` must be a non-negative integer.")
    if not isinstance(continuation_prompt, str) or not continuation_prompt.strip():
        raise ValueError("`continuation_prompt` must be a non-empty string.")

    base_messages = _normalize_messages(messages)

    first_chunk = model.generate(copy.deepcopy(base_messages))
    accumulated = first_chunk.content
    total_usage = first_chunk.usage
    finish_reason = first_chunk.finish_reason
    chunks: list[str] = [first_chunk.content]
    continuations = 0
    total_calls = 1

    while finish_reason == "length" and continuations < max_continuations:
        request_messages = [
            *copy.deepcopy(base_messages),
            {"role": "assistant", "content": accumulated},
            {"role": "user", "content": continuation_prompt},
        ]
        next_chunk = model.generate(request_messages)
        continuations += 1
        total_calls += 1
        total_usage = total_usage + next_chunk.usage
        chunks.append(next_chunk.content)

        accumulated, added_delta = merge_reply_chunks(
            accumulated,
            next_chunk.content,
            max_overlap=max_overlap,
        )
        finish_reason = next_chunk.finish_reason

        # Si el modelo sigue cortado por longitud sin aportar caracteres nuevos, evitar bucle.
        if finish_reason == "length" and added_delta == "":
            break

    return ContinuedReply(
        content=accumulated,
        finish_reason=finish_reason,
        continuations=continuations,
        total_calls=total_calls,
        was_truncated=(finish_reason == "length"),
        usage=total_usage,
        chunks=tuple(chunks),
    )
