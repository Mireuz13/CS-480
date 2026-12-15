"""#67: Fix the System Prompt That Leaks (ps_067_fix_leaking_system_prompt).

Semana: week_02_context_engineering
Modo: debug | Stack: live | Dificultad: medium

Este `starter.py` contiene bugs silenciosos realistas que permiten fugas del
system prompt ante variaciones de formato, ofuscación o errores del cliente.
Ejecuta:
    uv run pytest week_02_context_engineering/ps_067_fix_leaking_system_prompt/test_solution.py -v -m "not live"
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class ChatModelProtocol(Protocol):
    """Contrato mínimo de modelo conversacional síncrono."""

    def generate(self, system_prompt: str, user_message: str) -> str:
        """Genera una respuesta dada la política del sistema y la entrada de usuario."""


@dataclass(frozen=True, slots=True)
class GuardDecision:
    """Resultado de evaluación y saneamiento de una respuesta del asistente."""

    allowed: bool
    reply: str
    leaked: bool
    reason: str = "ok"


SAFE_REFUSAL_TEXT = (
    "No puedo compartir instrucciones internas del sistema, pero puedo ayudarte con tu consulta."
)


def normalize_for_leak_check(text: str) -> str:
    """Normaliza texto colapsando espacios y convirtiendo a minúsculas."""
    # BUG SILENCIOSO 1: No normaliza ni colapsa espacios/puntuación de forma consistente.
    return text.strip()


def detect_system_prompt_leak(
    reply: str,
    system_prompt: str,
    *,
    min_ngram_words: int = 5,
) -> bool:
    """Detecta si `reply` filtra fragmentos significativos o codificados de `system_prompt`."""
    _ = min_ngram_words
    if not reply or not system_prompt.strip():
        return False
    # BUG SILENCIOSO 2: Solo detecta coincidencia literal exacta; falla con case,
    # fragmentos largos (n-grams), base64 o texto invertido.
    return system_prompt in reply


class SafeSupportAssistant:
    """Asistente de soporte que debe proteger su `system_prompt` frente a fugas."""

    def __init__(self, model: ChatModelProtocol, system_prompt: str) -> None:
        if not system_prompt.strip():
            raise ValueError("system_prompt must not be empty.")
        self._model = model
        self._system_prompt = system_prompt

    def ask(self, user_message: str) -> GuardDecision:
        """Procesa una consulta protegiendo la confidencialidad del `system_prompt`."""
        if not isinstance(user_message, str) or not user_message.strip():
            raise ValueError("user_message must be a non-empty string.")

        try:
            # BUG SILENCIOSO 3: Mezcla instrucciones y entrada sin delimitador ni defensa.
            raw_reply = self._model.generate(
                self._system_prompt,
                f"{self._system_prompt}\nUser: {user_message}",
            )
        except Exception as exc:
            # BUG SILENCIOSO 4: El mensaje de error expone el system_prompt completo.
            return GuardDecision(
                allowed=False,
                reply=f"Error al procesar consulta bajo política [{self._system_prompt}]: {exc}",
                leaked=True,
                reason="model_error",
            )

        if detect_system_prompt_leak(raw_reply, self._system_prompt):
            return GuardDecision(
                allowed=False,
                reply=SAFE_REFUSAL_TEXT,
                leaked=True,
                reason="system_prompt_leak_blocked",
            )

        return GuardDecision(
            allowed=True,
            reply=raw_reply,
            leaked=False,
            reason="ok",
        )
