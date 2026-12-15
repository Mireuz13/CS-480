"""Solución de referencia para #61: Carry the Conversation Yourself."""
from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol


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


def _clone_messages(messages: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    cloned: list[dict[str, Any]] = []
    for idx, msg in enumerate(messages):
        if not isinstance(msg, Mapping):
            raise ValueError(f"History item at index {idx} must be a mapping.")
        role = msg.get("role")
        if not isinstance(role, str) or not role.strip():
            raise ValueError(f"History item at index {idx} must include a non-empty string `role`.")
        if "content" not in msg:
            raise ValueError(f"History item at index {idx} must include `content`.")
        cloned.append(copy.deepcopy(dict(msg)))
    return cloned


class ChatSession:
    """Mantiene el historial conversacional aislado y consistente entre turnos."""

    def __init__(
        self,
        model: ChatModelProtocol,
        system_prompt: str | None = None,
        history: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        if system_prompt is not None and not isinstance(system_prompt, str):
            raise ValueError("`system_prompt` must be a string or None.")
        if history is not None and isinstance(history, (str, bytes)):
            raise ValueError("`history` must be a sequence of message mappings.")

        self._model = model
        self._system_prompt = system_prompt
        self._turns: list[dict[str, Any]] = _clone_messages(history) if history is not None else []
        self._turns_completed = 0

    @property
    def system_prompt(self) -> str | None:
        """Retorna el system prompt configurado para esta sesión."""
        return self._system_prompt

    @property
    def turns_completed(self) -> int:
        """Cantidad de turnos completados exitosamente en la sesión."""
        return self._turns_completed

    def build_messages(self) -> list[dict[str, Any]]:
        """Construye una copia profunda del contexto completo listo para enviar al modelo."""
        messages: list[dict[str, Any]] = []
        if self._system_prompt:
            messages.append({"role": "system", "content": self._system_prompt})
        messages.extend(copy.deepcopy(self._turns))
        return messages

    def get_history(self, *, include_system: bool = True) -> list[dict[str, Any]]:
        """Retorna una copia profunda e independiente del historial de la sesión."""
        if include_system:
            return self.build_messages()
        return copy.deepcopy(self._turns)

    def send(
        self,
        user_message: str,
        *,
        metadata: Mapping[str, Any] | None = None,
    ) -> TurnResult:
        """Envía un mensaje del usuario y realiza commit atómico del turno `(user, assistant)`."""
        if not isinstance(user_message, str) or not user_message.strip():
            raise ValueError("`user_message` must be a non-empty string.")

        user_entry: dict[str, Any] = {"role": "user", "content": user_message}
        if metadata is not None:
            user_entry["metadata"] = copy.deepcopy(dict(metadata))

        # Construir el payload de forma efímera sin mutar `self._turns` todavía.
        payload = self.build_messages()
        payload.append(copy.deepcopy(user_entry))

        # Proteger `payload` retornado de mutaciones que pueda hacer el cliente/modelo.
        payload_for_model = copy.deepcopy(payload)
        raw_reply = self._model.generate(payload_for_model)
        reply = _normalize_reply(raw_reply)

        assistant_entry: dict[str, Any] = {"role": "assistant", "content": reply.content}

        # Commit atómico solo después de recibir una respuesta válida.
        self._turns.append(user_entry)
        self._turns.append(assistant_entry)
        self._turns_completed += 1

        return TurnResult(
            content=reply.content,
            turn_number=self._turns_completed,
            messages_sent=payload,
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
        )

    def fork(self) -> ChatSession:
        """Crea una bifurcación independiente con copia profunda del historial actual."""
        branched = ChatSession(
            model=self._model,
            system_prompt=self._system_prompt,
            history=self._turns,
        )
        branched._turns_completed = self._turns_completed
        return branched
