"""#61: Carry the Conversation Yourself (ps_061_carry_conversation_state).

Semana: week_02_context_engineering
Modo: debug | Stack: agent | Dificultad: easy

Este módulo implementa un gestor de sesiones multi-turno con bugs silenciosos
de producción inyectados (estado compartido entre sesiones, copia superficial,
omisión de respuestas `assistant` y mutación no atómica ante fallos).

Tu misión:
1. Ejecuta `pytest` para reproducir los fallos en los tests `@pytest.mark.debug`.
2. Corrige los bugs en `ChatSession` sin romper la API pública ni los type hints.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

# BUG SILENCIOSO #1: buffer mutable compartido entre sesiones creadas sin `history`.
_SHARED_DEFAULT_HISTORY: list[dict[str, Any]] = []


@dataclass(frozen=True, slots=True)
class ModelReply:
    """Respuesta estructurada devuelta por un modelo de chat."""

    content: str
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True, slots=True)
class TurnResult:
    """Resultado completo de ejecutar un turno conversacional."""

    content: str
    turn_number: int
    messages_sent: list[dict[str, Any]]
    input_tokens: int = 0
    output_tokens: int = 0


class ChatModelProtocol(Protocol):
    """Protocolo estructural mínimo para clientes/mocks de chat."""

    def generate(self, messages: list[dict[str, Any]]) -> ModelReply | str:
        """Genera una respuesta a partir de la lista completa de mensajes."""
        ...


def _normalize_reply(raw: ModelReply | str) -> ModelReply:
    if isinstance(raw, ModelReply):
        return raw
    if isinstance(raw, str):
        return ModelReply(content=raw)
    raise TypeError(f"Model reply must be ModelReply or str, got {type(raw).__name__}.")


class ChatSession:
    """Mantiene el historial conversacional de una sesión con un LLM stateless."""

    def __init__(
        self,
        model: ChatModelProtocol,
        system_prompt: str | None = None,
        history: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        self._model = model
        self._system_prompt = system_prompt
        self._turns_completed = 0

        # BUG SILENCIOSO #1 y #2:
        # - Si `history` es None, apunta al buffer global compartido.
        # - Si `history` es una lista, la reutiliza por referencia (muta al llamador).
        # - Si no es lista, solo realiza copia superficial de los dicts internos.
        if history is None:
            self._turns: list[dict[str, Any]] = _SHARED_DEFAULT_HISTORY
        elif isinstance(history, list):
            self._turns = history
        else:
            self._turns = [dict(msg) for msg in history]

    @property
    def system_prompt(self) -> str | None:
        """Retorna el system prompt configurado para esta sesión."""
        return self._system_prompt

    @property
    def turns_completed(self) -> int:
        """Cantidad de turnos completados exitosamente en la sesión."""
        return self._turns_completed

    def build_messages(self) -> list[dict[str, Any]]:
        """Construye la lista completa de mensajes lista para enviar al modelo."""
        messages: list[dict[str, Any]] = []
        if self._system_prompt:
            messages.append({"role": "system", "content": self._system_prompt})
        # BUG SILENCIOSO #2: expone los dicts internos sin copia profunda.
        messages.extend(self._turns)
        return messages

    def get_history(self, *, include_system: bool = True) -> list[dict[str, Any]]:
        """Retorna el historial actual de la sesión."""
        if include_system:
            return self.build_messages()
        # BUG SILENCIOSO #2: devuelve referencia directa a la lista interna.
        return self._turns

    def send(
        self,
        user_message: str,
        *,
        metadata: Mapping[str, Any] | None = None,
    ) -> TurnResult:
        """Envía un mensaje del usuario, llama al modelo y actualiza el historial."""
        if not isinstance(user_message, str) or not user_message.strip():
            raise ValueError("`user_message` must be a non-empty string.")

        user_entry: dict[str, Any] = {"role": "user", "content": user_message}
        if metadata is not None:
            user_entry["metadata"] = dict(metadata)

        # BUG SILENCIOSO #3: muta el historial ANTES de llamar al modelo (no atómico).
        self._turns.append(user_entry)
        payload = self.build_messages()

        raw_reply = self._model.generate(payload)
        reply = _normalize_reply(raw_reply)

        # BUG SILENCIOSO #4: olvida persistir la respuesta `assistant` en `self._turns`.
        self._turns_completed += 1
        return TurnResult(
            content=reply.content,
            turn_number=self._turns_completed,
            messages_sent=payload,
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
        )

    def fork(self) -> ChatSession:
        """Crea una bifurcación independiente a partir del historial actual."""
        # BUG SILENCIOSO #5: comparte la referencia a `self._turns` con el hijo.
        branched = ChatSession(
            model=self._model,
            system_prompt=self._system_prompt,
            history=self._turns,
        )
        branched._turns_completed = self._turns_completed
        return branched
