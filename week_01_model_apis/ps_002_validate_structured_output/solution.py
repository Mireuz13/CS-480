"""Solución de referencia para #02: Validate LLM Structured Output."""
from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

TModel = TypeVar("TModel", bound=BaseModel)

_CLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*?</think\s*>", re.IGNORECASE | re.DOTALL)
_UNCLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*\Z", re.IGNORECASE | re.DOTALL)
_FENCED_BLOCK_RE = re.compile(r"```(?:json|JSON)?[ \t]*\r?\n?(.*?)```", re.DOTALL)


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
    """Contrato estricto de decisión estructurada devuelta por el LLM."""

    model_config = ConfigDict(extra="forbid")

    action: DecisionAction
    priority: Literal["low", "medium", "high"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    summary: str = Field(..., min_length=1)
    tags: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("confidence", mode="before")
    @classmethod
    def _reject_bool_confidence(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("confidence must be a float in [0.0, 1.0], not a boolean.")
        return value

    @field_validator("summary")
    @classmethod
    def _validate_non_blank_summary(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("summary must not be empty or whitespace-only.")
        return cleaned


def _strip_reasoning_blocks(text: str) -> str:
    without_closed = _CLOSED_THINK_RE.sub("", text)
    return _UNCLOSED_THINK_RE.sub("", without_closed)


def _scan_first_json_object(candidate: str) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    idx = 0
    length = len(candidate)
    while idx < length:
        if candidate[idx] in ("{", "["):
            try:
                parsed, _ = decoder.raw_decode(candidate, idx)
                if isinstance(parsed, dict):
                    return parsed
                if isinstance(parsed, list):
                    raise ValueError("Expected a JSON object (`dict`), got a JSON array (`list`).")
            except json.JSONDecodeError:
                pass
        idx += 1
    return None


def extract_json_payload(raw_reply: str | Mapping[str, Any]) -> dict[str, Any]:
    """Extrae un objeto JSON (`dict`) desde texto crudo del modelo o un `Mapping`."""
    if isinstance(raw_reply, Mapping):
        return dict(raw_reply)
    if not isinstance(raw_reply, str) or not raw_reply.strip():
        raise ValueError("Model reply must be a non-empty JSON string or mapping.")

    cleaned = _strip_reasoning_blocks(raw_reply).strip()
    if not cleaned:
        raise ValueError("Model reply contained only reasoning blocks and no JSON object.")

    for match in _FENCED_BLOCK_RE.finditer(cleaned):
        block = match.group(1).strip()
        if not block:
            continue
        try:
            direct = json.loads(block)
            if isinstance(direct, dict):
                return direct
            if isinstance(direct, list):
                raise ValueError("Expected a JSON object (`dict`), got a JSON array (`list`).")
        except json.JSONDecodeError:
            found = _scan_first_json_object(block)
            if found is not None:
                return found

    found = _scan_first_json_object(cleaned)
    if found is not None:
        return found

    raise ValueError("No valid JSON object found in model reply.")


def _preview_value(value: Any, *, max_len: int = 80) -> str | None:
    if value is None:
        return None
    text = repr(value)
    if len(text) > max_len:
        return f"{text[: max_len - 3]}..."
    return text


def format_repair_prompt(
    schema: type[BaseModel],
    errors: Sequence[FieldErrorDetail],
) -> str:
    """Genera un mensaje de retroalimentación accionable para corregir la salida del LLM."""
    if not errors:
        return ""

    allowed_fields = ", ".join(sorted(schema.model_fields.keys())) or "(none)"
    lines = [
        f"Invalid output for schema `{schema.__name__}`. Allowed fields: [{allowed_fields}].",
        "Fix the following validation errors and return ONLY valid JSON:",
    ]
    for err in errors:
        preview_suffix = f" (got {err.input_preview})" if err.input_preview is not None else ""
        lines.append(f"- {err.field_path} [{err.error_type}]: {err.message}{preview_suffix}")
    return "\n".join(lines)


def _format_loc(loc: tuple[int | str, ...]) -> str:
    if not loc:
        return "__root__"
    return ".".join(str(part) for part in loc)


def validate_with_report(
    raw_reply: str | Mapping[str, Any],
    schema: type[TModel],
) -> tuple[TModel | None, ValidationReport]:
    """Valida `raw_reply` contra `schema` retornando `(instancia_o_None, ValidationReport)`."""
    try:
        payload = extract_json_payload(raw_reply)
    except ValueError as exc:
        err = FieldErrorDetail(
            field_path="__root__",
            error_type="json_invalid",
            message=str(exc),
            input_preview=_preview_value(raw_reply),
        )
        errors = (err,)
        report = ValidationReport(
            valid=False,
            schema_name=schema.__name__,
            errors=errors,
            repair_prompt=format_repair_prompt(schema, errors),
        )
        return None, report

    try:
        instance = schema.model_validate(payload)
    except ValidationError as exc:
        details = tuple(
            FieldErrorDetail(
                field_path=_format_loc(item["loc"]),
                error_type=str(item["type"]),
                message=str(item["msg"]),
                input_preview=_preview_value(item.get("input")),
            )
            for item in exc.errors()
        )
        report = ValidationReport(
            valid=False,
            schema_name=schema.__name__,
            errors=details,
            repair_prompt=format_repair_prompt(schema, details),
        )
        return None, report

    return instance, ValidationReport(
        valid=True,
        schema_name=schema.__name__,
        errors=(),
        repair_prompt="",
    )


def validate_structured_output(
    raw_reply: str | Mapping[str, Any],
    schema: type[TModel],
) -> TModel:
    """Valida `raw_reply` contra `schema` y retorna la instancia validada o lanza `StructuredOutputError`."""
    instance, report = validate_with_report(raw_reply, schema)
    if instance is None:
        raise StructuredOutputError(report)
    return instance
