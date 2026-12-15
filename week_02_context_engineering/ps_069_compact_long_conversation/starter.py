"""#69: Compact a Long Conversation Without Losing the Decision (ps_069_compact_long_conversation).

Semana: week_02_context_engineering
Modo: implement | Stack: live | Dificultad: medium

Implementa el estimador de tokens, agrupación atómica de tool calls, fusión de memoria
estructurada, cliente HTTP de compactación y `compact_conversation` respetando las firmas.
Ejecuta:
    uv run pytest week_02_context_engineering/ps_069_compact_long_conversation/test_solution.py -v -m "not live"
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import httpx

COMPACTION_TAG = "[COMPACTED_MEMORY]"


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
    """Estima tokens de un mensaje de chat de forma determinista.

    Fórmula esperada:
    - Suma de longitudes de `role`, `content` (si es `str`; si no es `None`, `json.dumps`),
      `tool_calls` (si existe, `json.dumps(..., sort_keys=True)`), `tool_call_id` y `name`.
    - Retorna `4 + math.ceil(total_chars / 4)`.
    """
    raise NotImplementedError("TODO: Implementa estimate_message_tokens en starter.py")


def estimate_messages_tokens(messages: Sequence[Mapping[str, Any]]) -> int:
    """Suma las estimaciones de tokens de toda la secuencia (`0` si está vacía)."""
    raise NotImplementedError("TODO: Implementa estimate_messages_tokens en starter.py")


def parse_compacted_memory(content: str) -> CompactedMemory | None:
    """Si `content` comienza con `COMPACTION_TAG`, parsea su JSON a `CompactedMemory`.

    Retorna `None` si no contiene `COMPACTION_TAG`; lanza `ValueError` si el bloque está malformado.
    """
    raise NotImplementedError("TODO: Implementa parse_compacted_memory en starter.py")


def format_memory_message(memory: CompactedMemory) -> dict[str, Any]:
    """Construye el mensaje `{"role": "system", "content": ...}` para la memoria compactada."""
    raise NotImplementedError("TODO: Implementa format_memory_message en starter.py")


def merge_memories(
    prior: CompactedMemory | None,
    incoming: CompactedMemory,
) -> CompactedMemory:
    """Fusiona `prior` e `incoming` preservando orden y deduplicando por texto normalizado."""
    raise NotImplementedError("TODO: Implementa merge_memories en starter.py")


def group_atomic_turns(messages: Sequence[Mapping[str, Any]]) -> list[list[dict[str, Any]]]:
    """Agrupa mensajes en unidades atómicas indivisibles sin mutar `messages`.

    Un mensaje `role == "assistant"` con lista no vacía en `"tool_calls"` se agrupa junto con
    todos los mensajes consecutivos siguientes cuyo `role == "tool"`.
    """
    raise NotImplementedError("TODO: Implementa group_atomic_turns en starter.py")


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
        """Envía los turnos desalojados y `prior_memory` al endpoint `/chat/completions`.

        Debe solicitar JSON estricto con claves `decisions`, `constraints`, `entities` y
        `open_questions`, limpiar posibles fences Markdown y devolver `CompactedMemory`.
        """
        raise NotImplementedError("TODO: Implementa OpenAICompactionSummarizer.summarize en starter.py")


def compact_conversation(
    messages: Sequence[Mapping[str, Any]],
    *,
    summarizer: CompactionSummarizer,
    max_input_tokens: int,
    keep_recent_groups: int = 2,
    max_summary_tokens: int = 256,
) -> CompactionResult:
    """Compacta turnos antiguos sin perder decisiones, restricciones, entidades ni preguntas abiertas.

    Reglas:
    1. Valida `messages` no vacío, `max_input_tokens > 0`, `keep_recent_groups >= 0` y
       `max_summary_tokens > 0`.
    2. Extrae los mensajes `system` iniciales y cualquier bloque previo `COMPACTION_TAG` como
       `prior_memory` (sin duplicar bloques de memoria).
    3. Si el total de tokens ya es `<= max_input_tokens`, retorna copia intacta (`compacted=False`).
    4. Conserva hasta `keep_recent_groups` grupos atómicos recientes intactos sin partir bloques
       `assistant(tool_calls) -> tool`; si no caben todos junto con `system` + `max_summary_tokens`,
       reduce progresivamente los grupos de la cola.
    5. Resume los turnos desalojados llamando a `summarizer.summarize(...)`, inserta un único
       mensaje de memoria justo después del bloque `system` inicial y verifica que
       `total_tokens <= max_input_tokens`.
    """
    raise NotImplementedError("TODO: Implementa compact_conversation en starter.py")
