"""Suite determinista pytest para w00_01: Tipado Estricto y Pydantic v2.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import dataclasses
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, is_typeddict

import pytest
from pydantic import ValidationError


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
RawEventDict = mod.RawEventDict
ToolMetadata = mod.ToolMetadata
ToolInvocation = mod.ToolInvocation
ModelResponsePayload = mod.ModelResponsePayload
validate_raw_event = mod.validate_raw_event
parse_model_response = mod.parse_model_response


def test_raw_event_dict_is_typed_dict_without_runtime_validation() -> None:
    assert is_typeddict(RawEventDict)
    raw: dict[str, Any] = {
        "tool_name": "buscar_orden",
        "arguments": {"order_id": "ORD-1"},
        "confidence": 99.0,
    }
    typed_view: RawEventDict = raw  # type: ignore[assignment]
    assert isinstance(typed_view, dict)
    assert typed_view["confidence"] == 99.0


def test_tool_metadata_is_frozen_slotted_dataclass() -> None:
    meta = ToolMetadata(name="buscar_orden", version="2.1.0", timeout_seconds=3.5)
    assert dataclasses.is_dataclass(ToolMetadata)
    assert hasattr(ToolMetadata, "__slots__")
    assert not hasattr(meta, "__dict__")
    assert meta.requires_confirmation is False

    with pytest.raises(dataclasses.FrozenInstanceError):
        meta.timeout_seconds = 10.0  # type: ignore[misc]


@pytest.mark.parametrize(
    ("name", "version", "timeout"),
    [
        ("", "1.0.0", 5.0),
        ("   ", "1.0.0", 5.0),
        ("search", "   ", 5.0),
        ("search", "1.0.0", 0.0),
        ("search", "1.0.0", -2.5),
    ],
)
def test_tool_metadata_rejects_invalid_values(name: str, version: str, timeout: float) -> None:
    with pytest.raises(ValueError):
        ToolMetadata(name=name, version=version, timeout_seconds=timeout)


def test_tool_invocation_validates_defaults_and_strips_tool_name() -> None:
    inv = ToolInvocation(tool_name="  buscar_orden  ")
    assert inv.tool_name == "buscar_orden"
    assert inv.arguments == {}
    assert inv.confidence == 1.0


@pytest.mark.parametrize(
    "bad_name",
    ["", "   ", "buscar orden", "1invalid", "tool$name"],
)
def test_tool_invocation_rejects_invalid_tool_name(bad_name: str) -> None:
    with pytest.raises(ValidationError):
        ToolInvocation(tool_name=bad_name)


def test_tool_invocation_forbids_extra_fields_and_checks_confidence_bounds() -> None:
    with pytest.raises(ValidationError):
        ToolInvocation(tool_name="search", confidence=1.01)
    with pytest.raises(ValidationError):
        ToolInvocation(tool_name="search", confidence=-0.01)
    with pytest.raises(ValidationError):
        ToolInvocation(tool_name="search", injected_admin=True)  # type: ignore[call-arg]


def test_validate_raw_event_bridges_typeddict_to_validated_model() -> None:
    valid_raw: RawEventDict = {
        "tool_name": "get_weather",
        "arguments": {"city": "Santiago"},
        "confidence": 0.85,
    }
    inv = validate_raw_event(valid_raw)
    assert isinstance(inv, ToolInvocation)
    assert inv.tool_name == "get_weather"
    assert inv.arguments == {"city": "Santiago"}
    assert inv.confidence == 0.85

    tampered_raw: dict[str, Any] = {
        "tool_name": "get_weather",
        "arguments": {},
        "confidence": 0.5,
        "extra_field": "unexpected",
    }
    with pytest.raises(ValidationError):
        validate_raw_event(tampered_raw)  # type: ignore[arg-type]


def test_parse_model_response_json_roundtrip_and_defaults() -> None:
    raw_json = """
    {
      "request_id": " req-42 ",
      "model": "gpt-4o-mini",
      "answer": "La orden está en camino.",
      "tool_calls": [
        {"tool_name": "buscar_orden", "arguments": {"order_id": "A-9"}, "confidence": 0.92}
      ],
      "total_tokens": 128
    }
    """
    payload = parse_model_response(raw_json)
    assert isinstance(payload, ModelResponsePayload)
    assert payload.request_id == "req-42"
    assert payload.total_tokens == 128
    assert len(payload.tool_calls) == 1
    assert payload.tool_calls[0].tool_name == "buscar_orden"

    minimal_json = '{"request_id": "r1", "model": "m1", "answer": "ok", "total_tokens": 0}'
    minimal = parse_model_response(minimal_json)
    assert minimal.tool_calls == []


@pytest.mark.parametrize(
    "bad_json",
    [
        "{not valid json",
        '{"request_id": "r1", "model": "m1", "answer": "ok", "total_tokens": -1}',
        '{"request_id": "r1", "model": "m1", "answer": "   ", "total_tokens": 5}',
        '{"request_id": "r1", "model": "m1", "answer": "ok", "total_tokens": 5, "extra": 1}',
        (
            '{"request_id": "r1", "model": "m1", "answer": "ok", "total_tokens": 5, '
            '"tool_calls": [{"tool_name": "ok", "unknown": 123}]}'
        ),
    ],
)
def test_parse_model_response_rejects_malformed_and_invalid_json(bad_json: str) -> None:
    with pytest.raises(ValidationError):
        parse_model_response(bad_json)
