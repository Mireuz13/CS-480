"""Solución de referencia para #39: Trim the Conversation, Keep the System Prompt."""
from __future__ import annotations

import copy
import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

MESSAGE_OVERHEAD_TOKENS = 4

TokenCounter = Callable[[Mapping[str, Any]], int]


@dataclass(frozen=True, slots=True)
class TrimResult:
    """Resultado detallado del recorte de historial bajo presupuesto de tokens."""

    messages: list[dict[str, Any]]
    total_tokens: int
    available_budget: int
    system_tokens: int
    kept_messages: int
    evicted_messages: int
    evicted_groups: int


def estimate_message_tokens(message: Mapping[str, Any]) -> int:
    """Estima deterministamente los tokens de un mensaje incluyendo su overhead de rol."""
    if not isinstance(message, Mapping):
        raise ValueError("Each message must be a mapping.")

    total_chars = len(str(message.get("role", "")))
    content = message.get("content")
    if content is not None:
        total_chars += len(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))

    tool_calls = message.get("tool_calls")
    if tool_calls:
        total_chars += len(json.dumps(tool_calls, sort_keys=True, ensure_ascii=False))

    for extra_key in ("tool_call_id", "name"):
        extra_val = message.get(extra_key)
        if isinstance(extra_val, str):
            total_chars += len(extra_val)

    return math.ceil(total_chars / 4) + MESSAGE_OVERHEAD_TOKENS


def count_messages_tokens(
    messages: Sequence[Mapping[str, Any]],
    *,
    token_counter: TokenCounter | None = None,
) -> int:
    """Suma el total de tokens de una secuencia de mensajes usando `token_counter`."""
    counter = token_counter or estimate_message_tokens
    return sum(counter(msg) for msg in messages)


def _clone_validated_messages(messages: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    if isinstance(messages, (str, bytes)):
        raise ValueError("`messages` must be a sequence of message mappings.")

    cloned: list[dict[str, Any]] = []
    for idx, msg in enumerate(messages):
        if not isinstance(msg, Mapping):
            raise ValueError(f"Message at index {idx} must be a mapping.")
        role = msg.get("role")
        if not isinstance(role, str) or not role.strip():
            raise ValueError(f"Message at index {idx} must have a non-empty string `role`.")
        cloned.append(copy.deepcopy(dict(msg)))
    return cloned


def group_atomic_turns(
    messages: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[list[dict[str, Any]]]]:
    """Separa el prefijo `system` y agrupa el historial restante en bloques atómicos."""
    cloned = _clone_validated_messages(messages)

    idx = 0
    total = len(cloned)
    pinned_system: list[dict[str, Any]] = []
    while idx < total and cloned[idx]["role"] == "system":
        pinned_system.append(cloned[idx])
        idx += 1

    groups: list[list[dict[str, Any]]] = []
    while idx < total:
        msg = cloned[idx]
        role = msg["role"]

        # Un `tool` suelto sin `assistant(tool_calls)` previo es huérfano: se descarta.
        if role == "tool":
            idx += 1
            continue

        raw_tool_calls = msg.get("tool_calls")
        if role == "assistant" and isinstance(raw_tool_calls, Sequence) and len(raw_tool_calls) > 0:
            expected_ids: list[str] = [
                str(tc["id"])
                for tc in raw_tool_calls
                if isinstance(tc, Mapping) and tc.get("id") is not None
            ]

            scan = idx + 1
            consecutive_tools: list[dict[str, Any]] = []
            while scan < total and cloned[scan]["role"] == "tool":
                consecutive_tools.append(cloned[scan])
                scan += 1

            if expected_ids:
                expected_set = set(expected_ids)
                matched_tools = [
                    t for t in consecutive_tools if str(t.get("tool_call_id")) in expected_set
                ]
                seen_ids = {str(t.get("tool_call_id")) for t in matched_tools}
                is_complete = expected_set.issubset(seen_ids)
                block_tools = matched_tools
            else:
                is_complete = len(consecutive_tools) >= len(raw_tool_calls)
                block_tools = consecutive_tools

            if is_complete:
                groups.append([msg, *block_tools])
            idx = scan
            continue

        groups.append([msg])
        idx += 1

    return pinned_system, groups


def trim_conversation_with_report(
    messages: Sequence[Mapping[str, Any]],
    *,
    max_tokens: int,
    reserve_output_tokens: int = 0,
    token_counter: TokenCounter | None = None,
) -> TrimResult:
    """Recorta los grupos más antiguos para ajustarse a `max_tokens - reserve_output_tokens`."""
    if isinstance(max_tokens, bool) or max_tokens <= 0:
        raise ValueError("`max_tokens` must be a positive integer.")
    if isinstance(reserve_output_tokens, bool) or reserve_output_tokens < 0:
        raise ValueError("`reserve_output_tokens` must be a non-negative integer.")
    if reserve_output_tokens >= max_tokens:
        raise ValueError("`reserve_output_tokens` must be strictly less than `max_tokens`.")

    available_budget = max_tokens - reserve_output_tokens
    counter = token_counter or estimate_message_tokens

    pinned_system, groups = group_atomic_turns(messages)
    system_tokens = sum(counter(msg) for msg in pinned_system)
    if system_tokens > available_budget:
        raise ValueError(
            f"System prompt consumes {system_tokens} tokens, exceeding available budget "
            f"of {available_budget} tokens."
        )

    used_tokens = system_tokens
    kept_reversed: list[list[dict[str, Any]]] = []
    for group in reversed(groups):
        group_tokens = sum(counter(msg) for msg in group)
        if used_tokens + group_tokens > available_budget:
            break
        kept_reversed.append(group)
        used_tokens += group_tokens

    kept_groups = list(reversed(kept_reversed))
    trimmed_messages = copy.deepcopy(
        [*pinned_system, *(msg for group in kept_groups for msg in group)]
    )

    return TrimResult(
        messages=trimmed_messages,
        total_tokens=used_tokens,
        available_budget=available_budget,
        system_tokens=system_tokens,
        kept_messages=len(trimmed_messages),
        evicted_messages=len(messages) - len(trimmed_messages),
        evicted_groups=len(groups) - len(kept_groups),
    )


def trim_conversation(
    messages: Sequence[Mapping[str, Any]],
    *,
    max_tokens: int,
    reserve_output_tokens: int = 0,
    token_counter: TokenCounter | None = None,
) -> list[dict[str, Any]]:
    """Retorna la lista recortada de mensajes preservando `system` y bloques atómicos."""
    return trim_conversation_with_report(
        messages,
        max_tokens=max_tokens,
        reserve_output_tokens=reserve_output_tokens,
        token_counter=token_counter,
    ).messages
