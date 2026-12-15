"""#02: Validate LLM Structured Output (ps_002_validate_structured_output).

Semana: week_01_model_apis
Modo: implement | Stack: stdlib | Dificultad: easy

Implementa las clases Pydantic y funciones públicas respetando firmas y type hints.
Ejecuta:
    uv run pytest week_01_model_apis/ps_002_validate_structured_output/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, Field

TModel = TypeVar("TModel", bound=BaseModel)


class DecisionAction(StrEnum):
    """Acciones permitidas para una decisión estructurada del agente."""

    REPLY = "reply"
    CALL_TOOL = "call_tool"
    ESCALATE = "escalate"


@dataclass(frozen=True, slots=True)
class FieldErrorDetail:
    """Detalle estructurado de un error de parsing o validación de esquema."""

    field_path: str
    error_type: str
    message: str
    input_preview: str | None = None


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Resultado estructurado de validar una respuesta contra un esquema Pydantic v2."""

    valid: bool
    schema_name: str
    errors: tuple[FieldErrorDetail, ...] = ()
    repair_prompt: str = ""


class StructuredOutputError(ValueError):
    """Error lanzado cuando la salida del LLM no cumple el contrato JSON/Pydantic."""

    def __init__(self, report: ValidationReport, message: str | None = None) -> None:
        self.report = report
        summary = message or (
            report.repair_prompt
            or f"Structured output validation failed for schema {report.schema_name}."
        )
        super().__init__(summary)


class AgentDecision(BaseModel):
    """Contrato estricto de decisión estructurada devuelta por el LLM.

    Requisitos:
    - `model_config = ConfigDict(extra="forbid")`
    - `action`: `DecisionAction` obligatorio.
    - `priority`: `Literal["low", "medium", "high"]` obligatorio.
    - `confidence`: `float` obligatorio en `[0.0, 1.0]` (rechazando valores `bool`).
    - `summary`: `str` obligatorio no vacío tras `.strip()`.
    - `tags`: `list[str]` opcional (por defecto `[]`, máximo 5 elementos).
    """

    action: DecisionAction
    priority: Literal["low", "medium", "high"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    summary: str = Field(..., min_length=1)
    tags: list[str] = Field(default_factory=list, max_length=5)


def extract_json_payload(raw_reply: str | Mapping[str, Any]) -> dict[str, Any]:
    """Extrae un objeto JSON (`dict`) desde texto crudo del modelo o un `Mapping`.

    Reglas:
    - Si `raw_reply` es un `Mapping`, retorna `dict(raw_reply)`.
    - Si `raw_reply` es un `str`, limpia bloques `<think>...</think>` (cerrados o truncados),
      revisa bloques cercados Markdown (```json ... ``` o ``` ... ```) y luego escanea
      objetos JSON mediante `json.JSONDecoder().raw_decode`.
    - Solo acepta objetos JSON (`dict`). Si está vacío, truncado o solo contiene arrays/primitivos,
      lanza `ValueError`.
    """
    raise NotImplementedError("TODO: Implementa extract_json_payload en starter.py")


def format_repair_prompt(
    schema: type[BaseModel],
    errors: Sequence[FieldErrorDetail],
) -> str:
    """Genera un mensaje de retroalimentación accionable para corregir la salida del LLM.

    - Si `errors` está vacío, retorna `""`.
    - Debe incluir `schema.__name__`, los campos permitidos (`sorted(schema.model_fields.keys())`),
      cada `field_path`, `error_type` y `message`, indicando devolver únicamente JSON válido.
    """
    raise NotImplementedError("TODO: Implementa format_repair_prompt en starter.py")


def validate_with_report(
    raw_reply: str | Mapping[str, Any],
    schema: type[TModel],
) -> tuple[TModel | None, ValidationReport]:
    """Valida `raw_reply` contra `schema` retornando `(instancia_o_None, ValidationReport)`.

    Nunca debe propagar `JSONDecodeError` o `pydantic.ValidationError`: los convierte en
    `FieldErrorDetail` dentro de `ValidationReport(valid=False, ...)` con `repair_prompt`.
    """
    raise NotImplementedError("TODO: Implementa validate_with_report en starter.py")


def validate_structured_output(
    raw_reply: str | Mapping[str, Any],
    schema: type[TModel],
) -> TModel:
    """Valida `raw_reply` contra `schema` y retorna la instancia validada o lanza `StructuredOutputError`."""
    raise NotImplementedError("TODO: Implementa validate_structured_output en starter.py")
