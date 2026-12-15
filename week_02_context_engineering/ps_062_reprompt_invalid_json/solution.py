"""Solución de referencia para #62: Ask Again When the JSON Is Wrong."""
from __future__ import annotations

import copy
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

TModel = TypeVar("TModel", bound=BaseModel)

_CLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*?</think\s*>", re.IGNORECASE | re.DOTALL)
_UNCLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*\Z", re.IGNORECASE | re.DOTALL)
_FENCED_BLOCK_RE = re.compile(r"```(?:json|JSON)?[ \t]*\r?\n?(.*?)```", re.DOTALL)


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


def extract_json_text(raw_reply: str) -> str:
    """Limpia bloques `<think>...</think>` y extrae contenido de cercas Markdown si existen."""
    if not isinstance(raw_reply, str):
        return ""
    without_closed = _CLOSED_THINK_RE.sub("", raw_reply)
    cleaned = _UNCLOSED_THINK_RE.sub("", without_closed).strip()
    if not cleaned:
        return ""

    match = _FENCED_BLOCK_RE.search(cleaned)
    if match is not None:
        return match.group(1).strip()
    return cleaned


def _format_loc(loc: tuple[int | str, ...]) -> str:
    if not loc:
        return "__root__"
    return ".".join(str(part) for part in loc)


def format_correction_message(
    error: json.JSONDecodeError | ValidationError,
    schema: type[BaseModel],
) -> str:
    """Formatea un único mensaje de corrección citando `JSONDecodeError` o `ValidationError`."""
    schema_name = schema.__name__
    allowed_fields = ", ".join(sorted(schema.model_fields.keys())) or "(none)"

    if isinstance(error, json.JSONDecodeError):
        return (
            f"Your previous reply failed with JSONDecodeError: {error.msg} "
            f"(line {error.lineno}, column {error.colno}).\n"
            f"Return ONLY a single valid JSON object matching schema `{schema_name}` "
            f"with fields [{allowed_fields}]."
        )

    lines = [
        f"Your previous JSON failed ValidationError for schema `{schema_name}` "
        f"(allowed fields: [{allowed_fields}]):"
    ]
    for item in error.errors():
        loc_str = _format_loc(item["loc"])
        err_type = str(item["type"])
        msg = str(item["msg"])
        lines.append(f"- {loc_str} [{err_type}]: {msg}")
    lines.append("Fix every listed error and return ONLY valid JSON.")
    return "\n".join(lines)


def generate_validated_json(
    model: ModelProtocol,
    messages: Sequence[Mapping[str, str]],
    schema: type[TModel],
    *,
    max_retries: int = 2,
) -> JsonRepairResult[TModel]:
    """Ejecuta el bucle de validación y auto-reparación sin contaminar el historial del usuario."""
    if isinstance(max_retries, bool) or max_retries < 0:
        raise ValueError("`max_retries` must be a non-negative integer.")
    if not isinstance(schema, type) or not issubclass(schema, BaseModel):
        raise ValueError("`schema` must be a Pydantic BaseModel subclass.")

    base_messages = _normalize_messages(messages)
    working_messages = copy.deepcopy(base_messages)
    error_history: list[str] = []

    max_attempts = max_retries + 1
    for attempt in range(max_attempts):
        raw_reply = model.generate(copy.deepcopy(working_messages))
        candidate = extract_json_text(raw_reply)

        try:
            payload = json.loads(candidate)
            parsed = schema.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            correction = format_correction_message(exc, schema)
            error_history.append(correction)
            if attempt < max_retries:
                # Reemplaza cualquier borrador previo en el buffer efímero:
                # siempre envía exactamente 1 borrador fallido + 1 mensaje de corrección.
                working_messages = [
                    *copy.deepcopy(base_messages),
                    {"role": "assistant", "content": raw_reply},
                    {"role": "user", "content": correction},
                ]
                continue
            raise JsonRepairExhaustedError(
                attempts=max_attempts,
                last_error=correction,
                error_history=tuple(error_history),
            ) from exc

        clean_history = [
            *copy.deepcopy(base_messages),
            {"role": "assistant", "content": raw_reply},
        ]
        return JsonRepairResult(
            parsed=parsed,
            raw_reply=raw_reply,
            attempts=attempt + 1,
            repairs_used=attempt,
            clean_history=clean_history,
            error_history=tuple(error_history),
        )

    raise AssertionError("Unreachable repair loop termination.")
