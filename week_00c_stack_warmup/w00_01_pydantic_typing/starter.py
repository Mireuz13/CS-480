"""w00_01: Tipado Estricto y Validación con Pydantic v2 (w00_01_pydantic_typing).

Semana: week_00c_stack_warmup
Modo: implement | Stack: stack | Dificultad: warmup

Implementa `ToolMetadata`, `ToolInvocation`, `ModelResponsePayload`,
`validate_raw_event` y `parse_model_response`.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_01_pydantic_typing/test_solution.py -v
"""
from __future__ import annotations

from typing import Any, TypedDict

from pydantic import BaseModel


class RawEventDict(TypedDict):
    """Contrato estático (solo mypy, sin validación en runtime) para eventos crudos."""

    tool_name: str
    arguments: dict[str, Any]
    confidence: float


class ToolMetadata:
    """Metadatos internos inmutables de una herramienta registrada.

    Debe implementarse como `@dataclass(frozen=True, slots=True)` con validación en
    `__post_init__`:
    - `name` y `version` no pueden estar vacíos ni ser solo espacios (`ValueError`).
    - `timeout_seconds` debe ser estrictamente mayor que 0 (`ValueError`).
    """

    name: str
    version: str
    timeout_seconds: float
    requires_confirmation: bool

    def __init__(
        self,
        name: str,
        version: str = "1.0.0",
        timeout_seconds: float = 5.0,
        requires_confirmation: bool = False,
    ) -> None:
        raise NotImplementedError(
            "TODO: Convierte ToolMetadata en @dataclass(frozen=True, slots=True) con __post_init__"
        )


class ToolInvocation(BaseModel):
    """Modelo Pydantic v2 estricto para validar una invocación de herramienta.

    Requisitos:
    - `model_config = ConfigDict(extra="forbid")`
    - `tool_name: str` obligatorio (min_length=1), normalizado con `.strip()` y validado
      mediante `@field_validator("tool_name")` contra `^[a-zA-Z_][a-zA-Z0-9_-]*$`.
    - `arguments: dict[str, Any]` opcional (por defecto `{}`).
    - `confidence: float` entre `0.0` y `1.0` inclusive (por defecto `1.0`).
    """


class ModelResponsePayload(BaseModel):
    """Payload estructurado completo devuelto por un LLM en formato JSON.

    Requisitos:
    - `model_config = ConfigDict(extra="forbid")`
    - `request_id: str`, `model: str`, `answer: str` obligatorios y no vacíos tras `.strip()`.
    - `tool_calls: list[ToolInvocation]` opcional (por defecto `[]`).
    - `total_tokens: int` obligatorio con `total_tokens >= 0`.
    """


def validate_raw_event(raw_event: RawEventDict) -> ToolInvocation:
    """Valida en runtime un `RawEventDict` convirtiéndolo en `ToolInvocation`.

    Args:
        raw_event: Diccionario tipado estáticamente proveniente de una fuente externa.

    Returns:
        Instancia validada de `ToolInvocation`.
    """
    raise NotImplementedError("TODO: Implementa validate_raw_event en starter.py")


def parse_model_response(raw_json: str) -> ModelResponsePayload:
    """Parsea y valida una cadena JSON directamente en `ModelResponsePayload`.

    Args:
        raw_json: Cadena JSON cruda devuelta por el modelo.

    Returns:
        Instancia validada de `ModelResponsePayload`.
    """
    raise NotImplementedError("TODO: Implementa parse_model_response en starter.py")
