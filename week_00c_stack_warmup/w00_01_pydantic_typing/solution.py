"""Solución de referencia para w00_01: Tipado Estricto y Validación con Pydantic v2."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, TypedDict

from pydantic import BaseModel, ConfigDict, Field, field_validator

_TOOL_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_-]*$")


class RawEventDict(TypedDict):
    """Contrato estático (solo mypy, sin validación en runtime) para eventos crudos."""

    tool_name: str
    arguments: dict[str, Any]
    confidence: float


@dataclass(frozen=True, slots=True)
class ToolMetadata:
    """Metadatos internos inmutables de una herramienta registrada."""

    name: str
    version: str = "1.0.0"
    timeout_seconds: float = 5.0
    requires_confirmation: bool = False

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("ToolMetadata.name must not be empty.")
        if not self.version.strip():
            raise ValueError("ToolMetadata.version must not be empty.")
        if math.isnan(self.timeout_seconds) or self.timeout_seconds <= 0.0:
            raise ValueError("ToolMetadata.timeout_seconds must be > 0.")


class ToolInvocation(BaseModel):
    """Modelo Pydantic v2 estricto para validar una invocación de herramienta."""

    model_config = ConfigDict(extra="forbid")

    tool_name: str = Field(..., min_length=1, description="Nombre identificador de la herramienta.")
    arguments: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("tool_name")
    @classmethod
    def _validate_tool_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not _TOOL_NAME_RE.fullmatch(cleaned):
            raise ValueError(
                "tool_name must match ^[a-zA-Z_][a-zA-Z0-9_-]*$ (no internal whitespace)."
            )
        return cleaned


class ModelResponsePayload(BaseModel):
    """Payload estructurado completo devuelto por un LLM en formato JSON."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(..., min_length=1)
    model: str = Field(..., min_length=1)
    answer: str = Field(..., min_length=1)
    tool_calls: list[ToolInvocation] = Field(default_factory=list)
    total_tokens: int = Field(..., ge=0)

    @field_validator("request_id", "model", "answer")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("String field must not be empty or whitespace-only.")
        return cleaned


def validate_raw_event(raw_event: RawEventDict) -> ToolInvocation:
    """Valida en runtime un `RawEventDict` convirtiéndolo en `ToolInvocation`."""
    return ToolInvocation.model_validate(raw_event)


def parse_model_response(raw_json: str) -> ModelResponsePayload:
    """Parsea y valida una cadena JSON directamente en `ModelResponsePayload`."""
    return ModelResponsePayload.model_validate_json(raw_json)
