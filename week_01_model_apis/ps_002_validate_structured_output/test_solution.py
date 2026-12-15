"""Suite determinista pytest para #02: Validate LLM Structured Output.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from enum import StrEnum
from pathlib import Path
from types import ModuleType
from typing import Literal

import pytest
from pydantic import BaseModel, ConfigDict, Field


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
DecisionAction = mod.DecisionAction
FieldErrorDetail = mod.FieldErrorDetail
ValidationReport = mod.ValidationReport
StructuredOutputError = mod.StructuredOutputError
AgentDecision = mod.AgentDecision
extract_json_payload = mod.extract_json_payload
format_repair_prompt = mod.format_repair_prompt
validate_with_report = mod.validate_with_report
validate_structured_output = mod.validate_structured_output


def test_extracts_and_validates_fenced_reply_with_think_block() -> None:
    raw = (
        "<think>Voy a escalar este ticket con baja confianza.</think>\n"
        "Aquí está la salida estructurada:\n"
        "```json\n"
        "{\n"
        '  "action": "escalate",\n'
        '  "priority": "high",\n'
        '  "confidence": 0.91,\n'
        '  "summary": "  Fallo crítico en pasarela de pagos.  ",\n'
        '  "tags": ["payments", "p1"]\n'
        "}\n"
        "```"
    )
    decision = validate_structured_output(raw, AgentDecision)
    assert isinstance(decision, AgentDecision)
    assert decision.action is DecisionAction.ESCALATE
    assert decision.priority == "high"
    assert decision.confidence == pytest.approx(0.91)
    assert decision.summary == "Fallo crítico en pasarela de pagos."
    assert decision.tags == ["payments", "p1"]


def test_validate_with_report_happy_path_on_mapping_and_defaults() -> None:
    payload = {
        "action": "reply",
        "priority": "low",
        "confidence": 0.75,
        "summary": "Respuesta estándar.",
    }
    decision, report = validate_with_report(payload, AgentDecision)
    assert decision is not None
    assert decision.tags == []
    assert report.valid is True
    assert report.schema_name == "AgentDecision"
    assert report.errors == ()
    assert report.repair_prompt == ""


def test_rejects_extra_fields_and_reports_extra_forbidden() -> None:
    payload = {
        "action": "call_tool",
        "priority": "medium",
        "confidence": 0.8,
        "summary": "Consultar orden.",
        "hallucinated_key": "should_fail",
    }
    instance, report = validate_with_report(payload, AgentDecision)
    assert instance is None
    assert report.valid is False
    assert len(report.errors) == 1
    assert report.errors[0].field_path == "hallucinated_key"
    assert report.errors[0].error_type == "extra_forbidden"
    assert "hallucinated_key" in report.repair_prompt
    assert "action" in report.repair_prompt


def test_rejects_missing_required_fields_with_structured_error() -> None:
    raw = '{"action": "reply"}'
    with pytest.raises(StructuredOutputError) as exc_info:
        validate_structured_output(raw, AgentDecision)

    report = exc_info.value.report
    assert report.valid is False
    missing_paths = {err.field_path for err in report.errors}
    assert {"priority", "confidence", "summary"} <= missing_paths
    assert all(err.error_type == "missing" for err in report.errors)
    assert "AgentDecision" in str(exc_info.value)


@pytest.mark.parametrize(
    ("field_name", "bad_value"),
    [
        ("confidence", -0.01),
        ("confidence", 1.05),
        ("confidence", True),
        ("action", "delete_database"),
        ("priority", "urgent"),
        ("summary", "   "),
        ("tags", ["a", "b", "c", "d", "e", "f"]),
    ],
)
def test_rejects_invalid_ranges_enums_literals_booleans_and_blanks(
    field_name: str,
    bad_value: object,
) -> None:
    payload: dict[str, object] = {
        "action": "reply",
        "priority": "medium",
        "confidence": 0.5,
        "summary": "Todo en orden.",
        "tags": ["ok"],
    }
    payload[field_name] = bad_value

    instance, report = validate_with_report(payload, AgentDecision)
    assert instance is None
    assert report.valid is False
    assert any(err.field_path == field_name for err in report.errors)
    assert field_name in report.repair_prompt


def test_nested_custom_schema_formats_dotted_field_paths() -> None:
    class Severity(StrEnum):
        WARN = "warn"
        ERROR = "error"

    class Finding(BaseModel):
        model_config = ConfigDict(extra="forbid")
        code: str = Field(..., min_length=2)
        severity: Severity
        line: int = Field(..., ge=1)

    class AuditResult(BaseModel):
        model_config = ConfigDict(extra="forbid")
        status: Literal["pass", "fail"]
        findings: list[Finding]

    raw = (
        '{"status": "fail", "findings": ['
        '{"code": "E1", "severity": "error", "line": 10}, '
        '{"code": "X", "severity": "fatal", "line": 0}'
        "]}"
    )
    instance, report = validate_with_report(raw, AuditResult)
    assert instance is None
    assert report.valid is False
    paths = {err.field_path for err in report.errors}
    assert "findings.1.code" in paths
    assert "findings.1.severity" in paths
    assert "findings.1.line" in paths
    assert "findings.1.severity" in report.repair_prompt


@pytest.mark.parametrize(
    "bad_raw",
    [
        "",
        "   \n ",
        "<think>Solo razonamiento sin salida final</think>",
        '{"action": "reply", "truncated": ',
        '[{"action": "reply"}]',
        "No hay JSON aquí, solo 42 palabras.",
    ],
)
def test_malformed_or_non_object_replies_produce_json_invalid_report(bad_raw: str) -> None:
    instance, report = validate_with_report(bad_raw, AgentDecision)
    assert instance is None
    assert report.valid is False
    assert len(report.errors) == 1
    assert report.errors[0].field_path == "__root__"
    assert report.errors[0].error_type == "json_invalid"
    assert "AgentDecision" in report.repair_prompt

    with pytest.raises(StructuredOutputError):
        validate_structured_output(bad_raw, AgentDecision)


def test_extract_json_payload_and_format_repair_prompt_helpers() -> None:
    extracted = extract_json_payload('Resultado: {"k": "v", "n": 2}')
    assert extracted == {"k": "v", "n": 2}
    assert format_repair_prompt(AgentDecision, ()) == ""

    prompt = format_repair_prompt(
        AgentDecision,
        [FieldErrorDetail(field_path="priority", error_type="literal_error", message="bad")],
    )
    assert "AgentDecision" in prompt
    assert "priority" in prompt
    assert "literal_error" in prompt
