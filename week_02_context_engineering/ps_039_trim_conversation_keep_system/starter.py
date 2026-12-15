"""#39: Trim the Conversation, Keep the System Prompt (ps_039_trim_conversation_keep_system).

Semana: week_02_context_engineering
Modo: implement | Stack: agent | Dificultad: medium

Implementa el recorte de historial bajo presupuesto de tokens preservando intacto
el system prompt inicial y la atomicidad de los bloques `assistant(tool_calls) -> tool`.
Ejecuta:
    .venv/bin/pytest week_02_context_engineering/ps_039_trim_conversation_keep_system -v -m "not live"
"""
from __future__ import annotations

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
    """Estima deterministamente los tokens de un mensaje incluyendo su overhead de rol.

    Reglas sugeridas:
    - Sumar la longitud de `role`, `content` (si no es `None`), `tool_call_id`, `name`
      y `json.dumps(tool_calls, sort_keys=True, ensure_ascii=False)` si existe `tool_calls`.
    - Retornar `math.ceil(total_chars / 4) + MESSAGE_OVERHEAD_TOKENS`.
    """
    raise NotImplementedError("TODO: Implementa estimate_message_tokens en starter.py")


def count_messages_tokens(
    messages: Sequence[Mapping[str, Any]],
    *,
    token_counter: TokenCounter | None = None,
) -> int:
    """Suma el total de tokens de una secuencia de mensajes usando `token_counter`."""
    raise NotImplementedError("TODO: Implementa count_messages_tokens en starter.py")


def group_atomic_turns(
    messages: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[list[dict[str, Any]]]]:
    """Separa el prefijo `system` y agrupa el historial restante en bloques atómicos.

    Reglas:
    - Todo mensaje inicial consecutivo con `role == "system"` va en `pinned_system`.
    - Un `assistant` con `tool_calls` no vacío se agrupa junto con todos sus mensajes
      consecutivos `role == "tool"` correspondientes en un único bloque indivisible.
    - Nunca emite mensajes `role == "tool"` huérfanos ni `assistant(tool_calls)` incompletos.
    - Copia profundamente cada mensaje para aislar al llamador.
    """
    raise NotImplementedError("TODO: Implementa group_atomic_turns en starter.py")


def trim_conversation_with_report(
    messages: Sequence[Mapping[str, Any]],
    *,
    max_tokens: int,
    reserve_output_tokens: int = 0,
    token_counter: TokenCounter | None = None,
) -> TrimResult:
    """Recorta los grupos más antiguos para ajustarse a `max_tokens - reserve_output_tokens`.

    Reglas:
    - Preserva siempre `pinned_system` al inicio; si excede `available_budget`, lanza `ValueError`.
    - Recorre los grupos atómicos desde el más reciente hacia el más antiguo y se detiene
      al primer grupo que excede el presupuesto restante (conservando una cola contigua).
    - Nunca muta `messages`.
    """
    raise NotImplementedError("TODO: Implementa trim_conversation_with_report en starter.py")


def trim_conversation(
    messages: Sequence[Mapping[str, Any]],
    *,
    max_tokens: int,
    reserve_output_tokens: int = 0,
    token_counter: TokenCounter | None = None,
) -> list[dict[str, Any]]:
    """Retorna la lista recortada de mensajes preservando `system` y bloques atómicos."""
    raise NotImplementedError("TODO: Implementa trim_conversation en starter.py")
