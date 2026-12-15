"""Suite determinista pytest para #62: Ask Again When the JSON Is Wrong."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Literal

import pytest
from pydantic import BaseModel, ConfigDict, Field, ValidationError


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
JsonRepairResult = mod.JsonRepairResult
JsonRepairExhaustedError = mod.JsonRepairExhaustedError
extract_json_text = mod.extract_json_text
format_correction_message = mod.format_correction_message
generate_validated_json = mod.generate_validated_json


class InvoicePayload(BaseModel):
    """Esquema estricto de prueba para extracción estructurada."""

    model_config = ConfigDict(extra="forbid")

    invoice_id: str = Field(..., min_length=3)
    amount: int = Field(..., gt=0)
    currency: Literal["USD", "EUR", "CLP"]


class ScriptedModel:
    """Mock determinista que entrega respuestas secuenciales y graba los mensajes enviados."""

    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.calls: list[list[dict[str, str]]] = []

    def generate(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(copy.deepcopy(messages))
        if not self._replies:
            raise AssertionError("No more scripted replies left in mock model.")
        return self._replies.pop(0)


def test_succeeds_on_first_attempt_without_repairs() -> None:
    model = ScriptedModel(['{"invoice_id": "INV-101", "amount": 250, "currency": "USD"}'])
    history = [
        {"role": "system", "content": "Return strict JSON."},
        {"role": "user", "content": "Extract invoice INV-101 for $250 USD."},
    ]

    result = generate_validated_json(model, history, InvoicePayload, max_retries=2)
    assert isinstance(result, JsonRepairResult)
    assert result.parsed == InvoicePayload(invoice_id="INV-101", amount=250, currency="USD")
    assert result.attempts == 1
    assert result.repairs_used == 0
    assert result.error_history == ()
    assert len(model.calls) == 1
    assert len(result.clean_history) == 3
    assert result.clean_history[-1]["role"] == "assistant"


def test_handles_fenced_json_and_think_blocks_without_wasting_retry() -> None:
    reply = (
        "<think>Calculating totals...</think>\n"
        "```json\n"
        '{"invoice_id": "INV-202", "amount": 90, "currency": "EUR"}\n'
        "```"
    )
    model = ScriptedModel([reply])
    result = generate_validated_json(
        model,
        [{"role": "user", "content": "Extract"}],
        InvoicePayload,
    )
    assert result.parsed.currency == "EUR"
    assert result.attempts == 1
    assert result.repairs_used == 0


def test_repairs_json_decode_error_with_exact_citation() -> None:
    bad_syntax = '{"invoice_id": "INV-303", "amount": 50,'
    fixed = '{"invoice_id": "INV-303", "amount": 50, "currency": "CLP"}'
    model = ScriptedModel([bad_syntax, fixed])

    result = generate_validated_json(
        model,
        [{"role": "user", "content": "Extract invoice"}],
        InvoicePayload,
        max_retries=2,
    )

    assert result.attempts == 2
    assert result.repairs_used == 1
    assert result.parsed.amount == 50

    retry_payload = model.calls[1]
    assert len(retry_payload) == 3
    assert retry_payload[1] == {"role": "assistant", "content": bad_syntax}
    assert retry_payload[2]["role"] == "user"
    assert "JSONDecodeError" in retry_payload[2]["content"]
    assert "line" in retry_payload[2]["content"]


def test_repairs_pydantic_validation_error_citing_failing_fields() -> None:
    bad_schema = '{"invoice_id": "X", "amount": -10, "currency": "MXN", "extra_field": true}'
    fixed = '{"invoice_id": "INV-404", "amount": 100, "currency": "USD"}'
    model = ScriptedModel([bad_schema, fixed])

    result = generate_validated_json(
        model,
        [
            {"role": "system", "content": "Strict JSON"},
            {"role": "user", "content": "Parse invoice"},
        ],
        InvoicePayload,
        max_retries=2,
    )

    assert result.attempts == 2
    assert result.repairs_used == 1
    assert result.parsed.invoice_id == "INV-404"

    retry_payload = model.calls[1]
    assert len(retry_payload) == 4
    correction_msg = retry_payload[-1]
    assert correction_msg["role"] == "user"
    assert "ValidationError" in correction_msg["content"]
    assert "InvoicePayload" in correction_msg["content"]
    for field_name in ("invoice_id", "amount", "currency", "extra_field"):
        assert field_name in correction_msg["content"]


def test_does_not_mutate_caller_history_and_clean_history_has_no_failed_drafts() -> None:
    failed_1 = "not valid json at all"
    failed_2 = '{"invoice_id": "INV-500", "amount": "twenty", "currency": "USD"}'
    valid = '{"invoice_id": "INV-500", "amount": 20, "currency": "USD"}'
    model = ScriptedModel([failed_1, failed_2, valid])

    caller_messages = [
        {"role": "system", "content": "Extract invoice JSON."},
        {"role": "user", "content": "Invoice INV-500 for $20 USD."},
    ]
    caller_snapshot = copy.deepcopy(caller_messages)

    result = generate_validated_json(model, caller_messages, InvoicePayload, max_retries=2)

    assert caller_messages == caller_snapshot
    assert result.attempts == 3
    assert result.repairs_used == 2
    assert len(result.error_history) == 2

    # En cada reintento se envía exactamente 1 mensaje de corrección (no se acumulan borradores).
    assert len(model.calls[1]) == 4
    assert len(model.calls[2]) == 4
    assert model.calls[2][2] == {"role": "assistant", "content": failed_2}
    assert "ValidationError" in model.calls[2][3]["content"]

    # El historial limpio final solo conserva el turno original + respuesta válida final.
    assert result.clean_history == [
        {"role": "system", "content": "Extract invoice JSON."},
        {"role": "user", "content": "Invoice INV-500 for $20 USD."},
        {"role": "assistant", "content": valid},
    ]


def test_exhausting_max_retries_raises_with_error_details() -> None:
    model = ScriptedModel(
        [
            "plain text prose",
            '{"invoice_id": "INV-999", "amount": 0, "currency": "USD"}',
            '{"invoice_id": "INV-999", "amount": -5, "currency": "USD"}',
        ]
    )
    caller_messages = [{"role": "user", "content": "Go"}]

    with pytest.raises(JsonRepairExhaustedError) as exc_info:
        generate_validated_json(model, caller_messages, InvoicePayload, max_retries=2)

    err = exc_info.value
    assert err.attempts == 3
    assert "ValidationError" in err.last_error
    assert len(err.error_history) == 3
    assert "JSONDecodeError" in err.error_history[0]
    assert caller_messages == [{"role": "user", "content": "Go"}]


def test_zero_max_retries_allows_only_single_attempt() -> None:
    model = ScriptedModel(['{"invoice_id": "A", "amount": 10, "currency": "USD"}'])
    with pytest.raises(JsonRepairExhaustedError) as exc_info:
        generate_validated_json(
            model,
            [{"role": "user", "content": "Extract"}],
            InvoicePayload,
            max_retries=0,
        )
    assert exc_info.value.attempts == 1
    assert len(model.calls) == 1


def test_extract_json_text_and_format_correction_helpers() -> None:
    assert extract_json_text("<think>ignore</think>\n```json\n{\"a\": 1}\n```") == '{"a": 1}'

    try:
        json.loads("{bad")
    except json.JSONDecodeError as dec_err:
        msg = format_correction_message(dec_err, InvoicePayload)
        assert "JSONDecodeError" in msg
        assert "InvoicePayload" in msg

    try:
        InvoicePayload.model_validate({"invoice_id": "OK1", "amount": -1, "currency": "USD"})
    except ValidationError as val_err:
        msg = format_correction_message(val_err, InvoicePayload)
        assert "ValidationError" in msg
        assert "amount" in msg


@pytest.mark.parametrize("bad_retries", [-1, True])
def test_invalid_inputs_raise_value_error(bad_retries: int | bool) -> None:
    model = ScriptedModel(['{"invoice_id": "INV-1", "amount": 1, "currency": "USD"}'])
    with pytest.raises(ValueError):
        generate_validated_json(
            model,
            [{"role": "user", "content": "Hi"}],
            InvoicePayload,
            max_retries=bad_retries,
        )
    with pytest.raises(ValueError):
        generate_validated_json(model, [], InvoicePayload)
    assert model.calls == []
