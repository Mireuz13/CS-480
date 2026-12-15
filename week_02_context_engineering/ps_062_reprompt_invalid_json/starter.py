"""#62: Ask Again When the JSON Is Wrong (ps_062_reprompt_invalid_json).

Semana: week_02_context_engineering
Modo: implement | Stack: agent | Dificultad: medium

Implementa el bucle de auto-reparación estructurada con Pydantic v2 y aislamiento
del historial permanente del usuario.
Ejecuta:
    .venv/bin/pytest week_02_context_engineering/ps_062_reprompt_invalid_json -v -m "not live"
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

TModel = TypeVar("TModel", bound=BaseModel)


class ModelProtocol(Protocol):
    """Protocolo estructural mínimo para invocar un modelo de chat."""

    def generate(self, messages: list[dict[str, str]]) -> str:
        """Genera una respuesta textual a partir de la lista de mensajes."""
        ...


@dataclass(frozen=True, slots=True)
class JsonRepairResult(Generic[TModel]):
    """Resultado completo tras validar o auto-reparar una salida JSON con Pydantic."""

    parsed: TModel
    raw_reply: str
    attempts: int
    repairs_used: int
    clean_history: list[dict[str, str]]
    error_history: tuple[str, ...] = ()


class JsonRepairExhaustedError(ValueError):
    """Se lanza cuando el modelo agota `max_retries` sin producir un JSON válido."""

    def __init__(
        self,
        *,
        attempts: int,
        last_error: str,
        error_history: tuple[str, ...] = (),
    ) -> None:
        self.attempts = attempts
        self.last_error = last_error
        self.error_history = error_history
        super().__init__(
            f"Failed to obtain valid structured JSON after {attempts} attempt(s). "
            f"Last error: {last_error}"
        )


def extract_json_text(raw_reply: str) -> str:
    """Limpia bloques `<think>...</think>` y extrae el contenido de cercas Markdown si existen.

    Args:
        raw_reply: Respuesta textual cruda del modelo.

    Returns:
        String candidato listo para pasarse a `json.loads(...)`.
    """
    raise NotImplementedError("TODO: Implementa extract_json_text en starter.py")


def format_correction_message(
    error: json.JSONDecodeError | ValidationError,
    schema: type[BaseModel],
) -> str:
    """Formatea un único mensaje de corrección citando `JSONDecodeError` o `ValidationError`.

    Reglas:
    - Si `error` es `json.JSONDecodeError`, incluir literalmente `"JSONDecodeError"`,
      el detalle `error.msg` y su posición (`lineno`, `colno`).
    - Si `error` es `ValidationError`, incluir literalmente `"ValidationError"`,
      el nombre del esquema `schema.__name__`, los campos permitidos y cada ruta/motivo
      reportado por `error.errors()`.
    """
    raise NotImplementedError("TODO: Implementa format_correction_message en starter.py")


def generate_validated_json(
    model: ModelProtocol,
    messages: Sequence[Mapping[str, str]],
    schema: type[TModel],
    *,
    max_retries: int = 2,
) -> JsonRepairResult[TModel]:
    """Ejecuta el bucle de validación y auto-reparación sin contaminar el historial del usuario.

    Flujo esperado:
    1. Valida `messages` (no vacío, cada item es un mapping con `role` y `content` str),
       `schema` (subclase de `BaseModel`) y `max_retries >= 0`.
    2. Llama a `model.generate(...)` sobre una copia de `messages`.
    3. Extrae texto JSON (`extract_json_text`), parsea con `json.loads` y valida con
       `schema.model_validate(...)`.
    4. Si ocurre `json.JSONDecodeError` o `ValidationError` y quedan reintentos:
       construye un payload temporal `[...base_messages, {"role": "assistant", "content": raw_reply},
       {"role": "user", "content": correction}]` con exactamente un mensaje de corrección y reintenta.
    5. Nunca muta `messages` del llamador. Al tener éxito, retorna `clean_history` compuesto
       únicamente por los mensajes originales seguidos de la respuesta final válida.
    6. Si agota `1 + max_retries` intentos, lanza `JsonRepairExhaustedError`.
    """
    raise NotImplementedError("TODO: Implementa generate_validated_json en starter.py")
