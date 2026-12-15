"""Solución de referencia para #69: Compact a Long Conversation Without Losing the Decision."""
from __future__ import annotations

import copy
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import httpx

COMPACTION_TAG = "[COMPACTED_MEMORY]"
_FENCED_JSON_RE = re.compile(r"```(?:json|JSON)?[ \t]*\r?\n?(.*?)```", re.DOTALL)


def _dedupe_items(items: Sequence[str]) -> tuple[str, ...]:
    """Deduplica strings no vacíos preservando el primer casing y el orden."""
    seen: set[str] = set()
    result: list[str] = []
    for raw in items:
        cleaned = raw.strip()
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return tuple(result)


@dataclass(frozen=True, slots=True)
class CompactedMemory:
    """Memoria estructurada de hechos críticos preservados tras compactar turnos."""

    decisions: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    entities: tuple[str, ...] = ()
    open_questions: tuple[str, ...] = ()
    turns_compacted: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serializa la memoria a un diccionario JSON estable."""
        return {
            "decisions": list(self.decisions),
            "constraints": list(self.constraints),
            "entities": list(self.entities),
            "open_questions": list(self.open_questions),
            "turns_compacted": self.turns_compacted,
        }

    def to_message_content(self) -> str:
        """Renderiza la memoria con la etiqueta `COMPACTION_TAG` y JSON canónico."""
        payload = json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)
        return f"{COMPACTION_TAG}\n{payload}"

    @classmethod
    def from_mapping(
        cls,
        data: Mapping[str, Any],
        *,
        turns_compacted: int | None = None,
    ) -> CompactedMemory:
        """Construye `CompactedMemory` validando y normalizando listas de strings."""

        def _extract_str_list(field: str) -> tuple[str, ...]:
            raw = data.get(field, ())
            if raw is None:
                return ()
            if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
                raise ValueError(f"Field {field!r} in compacted memory must be a list of strings.")
            return _dedupe_items([str(item) for item in raw])

        raw_turns = data.get("turns_compacted", 0)
        resolved_turns = (
            turns_compacted
            if turns_compacted is not None
            else (int(raw_turns) if isinstance(raw_turns, int) and not isinstance(raw_turns, bool) else 0)
        )
        return cls(
            decisions=_extract_str_list("decisions"),
            constraints=_extract_str_list("constraints"),
            entities=_extract_str_list("entities"),
            open_questions=_extract_str_list("open_questions"),
            turns_compacted=max(0, resolved_turns),
        )


@dataclass(frozen=True, slots=True)
class CompactionResult:
    """Resultado de compactar una conversación bajo un presupuesto de tokens."""

    messages: list[dict[str, Any]]
    memory: CompactedMemory | None
    compacted: bool
    evicted_count: int
    total_tokens: int


@runtime_checkable
class CompactionSummarizer(Protocol):
    """Protocolo inyectable para resumir turnos desalojados en `CompactedMemory`."""

    def summarize(
        self,
        evicted_messages: Sequence[Mapping[str, Any]],
        *,
        prior_memory: CompactedMemory | None = None,
        max_summary_tokens: int = 256,
    ) -> CompactedMemory:
        """Resume `evicted_messages` fusionando opcionalmente `prior_memory`."""
        ...


def estimate_message_tokens(message: Mapping[str, Any]) -> int:
    """Estima tokens de un mensaje de chat de forma determinista."""
    role = str(message.get("role", ""))
    raw_content = message.get("content")
    if raw_content is None:
        content_text = ""
    elif isinstance(raw_content, str):
        content_text = raw_content
    else:
        content_text = json.dumps(raw_content, ensure_ascii=False, sort_keys=True)

    tool_calls = message.get("tool_calls")
    tool_calls_text = (
        json.dumps(tool_calls, ensure_ascii=False, sort_keys=True) if tool_calls else ""
    )
    tool_call_id = str(message.get("tool_call_id") or "")
    name = str(message.get("name") or "")

    total_chars = (
        len(role) + len(content_text) + len(tool_calls_text) + len(tool_call_id) + len(name)
    )
    return 4 + math.ceil(total_chars / 4)


def estimate_messages_tokens(messages: Sequence[Mapping[str, Any]]) -> int:
    """Suma las estimaciones de tokens de toda la secuencia (`0` si está vacía)."""
    return sum(estimate_message_tokens(msg) for msg in messages)


def parse_compacted_memory(content: str) -> CompactedMemory | None:
    """Si `content` comienza con `COMPACTION_TAG`, parsea su JSON a `CompactedMemory`."""
    stripped = content.lstrip()
    if not stripped.startswith(COMPACTION_TAG):
        return None
    json_part = stripped[len(COMPACTION_TAG) :].strip()
    if not json_part:
        raise ValueError("Compacted memory block has no JSON payload.")
    try:
        parsed = json.loads(json_part)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON inside compacted memory block: {exc}") from exc
    if not isinstance(parsed, Mapping):
        raise ValueError("Compacted memory payload must be a JSON object.")
    return CompactedMemory.from_mapping(parsed)


def format_memory_message(memory: CompactedMemory) -> dict[str, Any]:
    """Construye el mensaje `system` que encapsula la memoria compactada."""
    return {"role": "system", "content": memory.to_message_content()}


def merge_memories(
    prior: CompactedMemory | None,
    incoming: CompactedMemory,
) -> CompactedMemory:
    """Fusiona `prior` e `incoming` preservando orden y deduplicando por texto normalizado."""
    if prior is None:
        return CompactedMemory(
            decisions=_dedupe_items(incoming.decisions),
            constraints=_dedupe_items(incoming.constraints),
            entities=_dedupe_items(incoming.entities),
            open_questions=_dedupe_items(incoming.open_questions),
            turns_compacted=max(0, incoming.turns_compacted),
        )
    return CompactedMemory(
        decisions=_dedupe_items([*prior.decisions, *incoming.decisions]),
        constraints=_dedupe_items([*prior.constraints, *incoming.constraints]),
        entities=_dedupe_items([*prior.entities, *incoming.entities]),
        open_questions=_dedupe_items([*prior.open_questions, *incoming.open_questions]),
        turns_compacted=max(0, prior.turns_compacted) + max(0, incoming.turns_compacted),
    )


def group_atomic_turns(messages: Sequence[Mapping[str, Any]]) -> list[list[dict[str, Any]]]:
    """Agrupa mensajes en unidades atómicas indivisibles sin mutar `messages`."""
    groups: list[list[dict[str, Any]]] = []
    idx = 0
    total = len(messages)
    while idx < total:
        current = copy.deepcopy(dict(messages[idx]))
        role = current.get("role")
        tool_calls = current.get("tool_calls")
        if role == "assistant" and isinstance(tool_calls, Sequence) and not isinstance(tool_calls, (str, bytes)) and len(tool_calls) > 0:
            group = [current]
            idx += 1
            while idx < total and messages[idx].get("role") == "tool":
                group.append(copy.deepcopy(dict(messages[idx])))
                idx += 1
            groups.append(group)
        else:
            groups.append([current])
            idx += 1
    return groups


def _extract_json_dict(raw_reply: str) -> dict[str, Any]:
    cleaned = raw_reply.strip()
    match = _FENCED_JSON_RE.search(cleaned)
    if match:
        cleaned = match.group(1).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Summarizer reply is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("Summarizer reply JSON must be an object.")
    return parsed


class OpenAICompactionSummarizer:
    """Implementación HTTP de `CompactionSummarizer` compatible con `/chat/completions`."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("`api_key` must be a non-empty string.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("`model` must be a non-empty string.")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("`base_url` must be a non-empty string.")
        if isinstance(timeout, bool) or timeout <= 0.0:
            raise ValueError("`timeout` must be positive.")
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)
        self._transport = transport

    def summarize(
        self,
        evicted_messages: Sequence[Mapping[str, Any]],
        *,
        prior_memory: CompactedMemory | None = None,
        max_summary_tokens: int = 256,
    ) -> CompactedMemory:
        """Envía turnos desalojados y `prior_memory` al endpoint `/chat/completions`."""
        if isinstance(max_summary_tokens, bool) or max_summary_tokens <= 0:
            raise ValueError("`max_summary_tokens` must be a positive integer.")

        instruction = (
            "Compact the evicted conversation turns into a single JSON object with keys: "
            '"decisions" (list[str]), "constraints" (list[str]), "entities" (list[str]), '
            '"open_questions" (list[str]). Merge and preserve all still-valid items from '
            "prior_memory without losing exact numbers, file paths, or technical choices. "
            "Return ONLY valid JSON."
        )
        prompt_payload = {
            "prior_memory": prior_memory.to_dict() if prior_memory is not None else None,
            "evicted_turns": [dict(msg) for msg in evicted_messages],
        }
        request_body: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.0,
            "max_tokens": max_summary_tokens,
            "messages": [
                {"role": "system", "content": instruction},
                {"role": "user", "content": json.dumps(prompt_payload, ensure_ascii=False)},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(transport=self._transport, timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=request_body,
                )
        except httpx.HTTPError as exc:
            raise ValueError(f"Compaction HTTP request failed: {exc}") from exc

        if response.status_code >= 400:
            raise ValueError(
                f"Compaction endpoint returned HTTP {response.status_code}: {response.text}"
            )

        try:
            data = response.json()
            reply_text = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"Unexpected compaction API response format: {exc}") from exc

        if not isinstance(reply_text, str) or not reply_text.strip():
            raise ValueError("Compaction API returned empty content.")

        parsed = _extract_json_dict(reply_text)
        base_turns = prior_memory.turns_compacted if prior_memory is not None else 0
        return CompactedMemory.from_mapping(
            parsed,
            turns_compacted=base_turns + len(evicted_messages),
        )


def _trim_memory_to_budget(memory: CompactedMemory, max_allowed_tokens: int) -> CompactedMemory:
    """Recorta elementos de menor prioridad si la memoria serializada excede `max_allowed_tokens`."""
    current = memory
    while estimate_message_tokens(format_memory_message(current)) > max_allowed_tokens:
        if current.open_questions:
            current = CompactedMemory(
                decisions=current.decisions,
                constraints=current.constraints,
                entities=current.entities,
                open_questions=current.open_questions[:-1],
                turns_compacted=current.turns_compacted,
            )
        elif current.entities:
            current = CompactedMemory(
                decisions=current.decisions,
                constraints=current.constraints,
                entities=current.entities[:-1],
                open_questions=current.open_questions,
                turns_compacted=current.turns_compacted,
            )
        elif current.constraints:
            current = CompactedMemory(
                decisions=current.decisions,
                constraints=current.constraints[:-1],
                entities=current.entities,
                open_questions=current.open_questions,
                turns_compacted=current.turns_compacted,
            )
        elif current.decisions:
            current = CompactedMemory(
                decisions=current.decisions[:-1],
                constraints=current.constraints,
                entities=current.entities,
                open_questions=current.open_questions,
                turns_compacted=current.turns_compacted,
            )
        else:
            raise ValueError("Remaining token budget is too small to hold compacted memory.")
    return current


def compact_conversation(
    messages: Sequence[Mapping[str, Any]],
    *,
    summarizer: CompactionSummarizer,
    max_input_tokens: int,
    keep_recent_groups: int = 2,
    max_summary_tokens: int = 256,
) -> CompactionResult:
    """Compacta turnos antiguos preservando decisiones, restricciones, entidades y preguntas abiertas."""
    if isinstance(messages, (str, bytes)) or not messages:
        raise ValueError("`messages` must be a non-empty sequence.")
    if isinstance(max_input_tokens, bool) or max_input_tokens <= 0:
        raise ValueError("`max_input_tokens` must be a positive integer.")
    if isinstance(keep_recent_groups, bool) or keep_recent_groups < 0:
        raise ValueError("`keep_recent_groups` must be a non-negative integer.")
    if isinstance(max_summary_tokens, bool) or max_summary_tokens <= 0:
        raise ValueError("`max_summary_tokens` must be a positive integer.")

    leading_system: list[dict[str, Any]] = []
    prior_memory: CompactedMemory | None = None
    conversational: list[dict[str, Any]] = []

    in_leading_system = True
    for raw_msg in messages:
        msg = copy.deepcopy(dict(raw_msg))
        role = msg.get("role")
        content = msg.get("content")
        if role == "system" and isinstance(content, str):
            parsed_mem = parse_compacted_memory(content)
            if parsed_mem is not None:
                prior_memory = (
                    parsed_mem if prior_memory is None else merge_memories(prior_memory, parsed_mem)
                )
                continue
        if in_leading_system and role == "system":
            leading_system.append(msg)
        else:
            in_leading_system = False
            conversational.append(msg)

    current_tokens = estimate_messages_tokens(messages)
    if current_tokens <= max_input_tokens:
        copied = [copy.deepcopy(dict(m)) for m in messages]
        return CompactionResult(
            messages=copied,
            memory=prior_memory,
            compacted=False,
            evicted_count=0,
            total_tokens=current_tokens,
        )

    groups = group_atomic_turns(conversational)
    if not groups:
        raise ValueError("No conversational turns available to compact within `max_input_tokens`.")

    system_tokens = estimate_messages_tokens(leading_system)
    empty_memory_tokens = estimate_message_tokens(format_memory_message(CompactedMemory()))
    if system_tokens + empty_memory_tokens > max_input_tokens:
        raise ValueError("`max_input_tokens` cannot accommodate system prompt and compacted memory.")

    # Buscar cuántos grupos recientes pueden conservarse enteros sin superar el presupuesto
    max_tail = min(keep_recent_groups, len(groups) - 1) if len(groups) > 1 else (0 if keep_recent_groups == 0 else 1)
    if len(groups) == 1 and keep_recent_groups > 0:
        raise ValueError("Single atomic group exceeds `max_input_tokens` and cannot be compacted.")

    chosen_tail_count: int | None = None
    for candidate_k in range(max_tail, -1, -1):
        tail_groups = groups[len(groups) - candidate_k :] if candidate_k > 0 else []
        tail_flat = [m for grp in tail_groups for m in grp]
        tail_tokens = estimate_messages_tokens(tail_flat)
        if system_tokens + max_summary_tokens + tail_tokens <= max_input_tokens:
            chosen_tail_count = candidate_k
            break

    if chosen_tail_count is None:
        for candidate_k in range(max_tail, -1, -1):
            tail_groups = groups[len(groups) - candidate_k :] if candidate_k > 0 else []
            tail_flat = [m for grp in tail_groups for m in grp]
            tail_tokens = estimate_messages_tokens(tail_flat)
            if system_tokens + empty_memory_tokens + tail_tokens <= max_input_tokens:
                chosen_tail_count = candidate_k
                break

    if chosen_tail_count is None:
        raise ValueError("Unable to fit system prompt and compacted memory inside `max_input_tokens`.")

    split_idx = len(groups) - chosen_tail_count
    evicted_groups = groups[:split_idx]
    kept_groups = groups[split_idx:]
    evicted_flat = [m for grp in evicted_groups for m in grp]
    kept_flat = [m for grp in kept_groups for m in grp]

    tail_tokens = estimate_messages_tokens(kept_flat)
    available_for_memory = min(max_summary_tokens, max_input_tokens - system_tokens - tail_tokens)
    if available_for_memory < empty_memory_tokens:
        raise ValueError("Insufficient remaining budget for compacted memory.")

    raw_memory = summarizer.summarize(
        evicted_flat,
        prior_memory=prior_memory,
        max_summary_tokens=available_for_memory,
    )
    prior_turns = prior_memory.turns_compacted if prior_memory is not None else 0
    normalized_memory = CompactedMemory(
        decisions=_dedupe_items(raw_memory.decisions),
        constraints=_dedupe_items(raw_memory.constraints),
        entities=_dedupe_items(raw_memory.entities),
        open_questions=_dedupe_items(raw_memory.open_questions),
        turns_compacted=prior_turns + len(evicted_flat),
    )
    bounded_memory = _trim_memory_to_budget(normalized_memory, available_for_memory)
    memory_msg = format_memory_message(bounded_memory)

    final_messages = [*leading_system, memory_msg, *kept_flat]
    final_tokens = estimate_messages_tokens(final_messages)
    return CompactionResult(
        messages=final_messages,
        memory=bounded_memory,
        compacted=True,
        evicted_count=len(evicted_flat),
        total_tokens=final_tokens,
    )
