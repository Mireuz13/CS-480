"""Suite determinista pytest para MP1 (Proyecto 08): Build a Model Client.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import dataclasses
import importlib.util
import os
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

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
ModelClientError = mod.ModelClientError
TransientError = mod.TransientError
PermanentError = mod.PermanentError
StructuredValidationError = mod.StructuredValidationError
ModelMessage = mod.ModelMessage
UsageStats = mod.UsageStats
ModelPricing = mod.ModelPricing
ModelResponse = mod.ModelResponse
StreamEvent = mod.StreamEvent
calculate_cost_usd = mod.calculate_cost_usd
compute_backoff_delay = mod.compute_backoff_delay
strip_reasoning_blocks = mod.strip_reasoning_blocks
extract_json_from_reply = mod.extract_json_from_reply
iter_sse_events = mod.iter_sse_events
ResilientModelClient = mod.ResilientModelClient


class ScriptedTransport:
    """Transporte fake determinista para pruebas offline de completado y streaming."""

    def __init__(
        self,
        generate_steps: Sequence[Any] = (),
        stream_steps: Sequence[Any] = (),
    ) -> None:
        self._generate_steps = list(generate_steps)
        self._stream_steps = list(stream_steps)
        self.generate_calls: list[dict[str, Any]] = []
        self.stream_calls: list[dict[str, Any]] = []

    def generate(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> Any:
        self.generate_calls.append(
            {
                "messages": messages,
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
        )
        if not self._generate_steps:
            raise AssertionError("ScriptedTransport.generate called more times than expected.")
        step = self._generate_steps.pop(0)
        if callable(step):
            return step(messages, model, max_tokens, temperature)
        if isinstance(step, BaseException):
            raise step
        return step

    def stream(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> Iterable[str | bytes]:
        self.stream_calls.append(
            {
                "messages": messages,
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
        )
        if not self._stream_steps:
            raise AssertionError("ScriptedTransport.stream called more times than expected.")
        step = self._stream_steps.pop(0)
        if callable(step):
            result: Iterable[str | bytes] = step(messages, model, max_tokens, temperature)
            return result
        if isinstance(step, BaseException):
            raise step
        chunks: Iterable[str | bytes] = step
        return chunks


# ---------------------------------------------------------------------------
# Etapa 1: Transport & Modelos de Respuesta / Uso
# ---------------------------------------------------------------------------


def test_stage1_dataclasses_frozen_and_validated() -> None:
    msg = ModelMessage(role="user", content="Hola", name="student")
    assert msg.to_dict() == {"role": "user", "content": "Hola", "name": "student"}
    with pytest.raises(dataclasses.FrozenInstanceError):
        msg.content = "Mutated"
    assert dataclasses.is_dataclass(msg)

    with pytest.raises(ValueError):
        ModelMessage(role="moderator", content="invalid role")

    u1 = UsageStats(input_tokens=100, output_tokens=20, cached_tokens=40, reasoning_tokens=10)
    u2 = UsageStats(input_tokens=50, output_tokens=10, cached_tokens=10, reasoning_tokens=5)
    assert u1.uncached_input_tokens == 60
    assert u1.total_tokens == 130
    combined = u1 + u2
    assert combined == UsageStats(
        input_tokens=150,
        output_tokens=30,
        cached_tokens=50,
        reasoning_tokens=15,
    )

    with pytest.raises(ValueError):
        UsageStats(input_tokens=-1)
    with pytest.raises(ValueError):
        UsageStats(output_tokens=True)

    pricing = ModelPricing(input_per_million=2.0, output_per_million=10.0)
    assert pricing.effective_cached_input_per_million == 2.0
    assert pricing.effective_reasoning_per_million == 10.0
    with pytest.raises(ValueError):
        ModelPricing(input_per_million=-0.5, output_per_million=1.0)
    with pytest.raises(ValueError):
        ModelPricing(input_per_million=float("nan"), output_per_million=1.0)

    assert ModelResponse(content="x", finish_reason="length").is_truncated is True
    assert ModelResponse(content="x", finish_reason="max_tokens").is_truncated is True
    assert ModelResponse(content="x", finish_reason="stop").is_truncated is False


def test_stage1_exceptions_hierarchy_and_metadata() -> None:
    transient = TransientError("rate limit", status_code=429, retry_after=2.5)
    permanent = PermanentError("bad request", status_code=400)
    structured = StructuredValidationError(
        "schema mismatch",
        attempts=3,
        last_raw_text="{bad}",
        last_error="Invalid JSON",
    )

    assert isinstance(transient, ModelClientError)
    assert isinstance(permanent, ModelClientError)
    assert isinstance(structured, ModelClientError)
    assert transient.status_code == 429
    assert transient.retry_after == 2.5
    assert permanent.status_code == 400
    assert structured.attempts == 3
    assert structured.last_raw_text == "{bad}"
    assert structured.last_error == "Invalid JSON"


# ---------------------------------------------------------------------------
# Etapa 2: Retries & Cálculo de Costos
# ---------------------------------------------------------------------------


def test_stage2_calculate_cost_usd_with_cached_and_reasoning_tokens() -> None:
    pricing = ModelPricing(
        input_per_million=2.0,
        cached_input_per_million=0.5,
        output_per_million=10.0,
        reasoning_per_million=10.0,
    )
    usage = UsageStats(
        input_tokens=500_000,
        cached_tokens=400_000,
        output_tokens=10_000,
        reasoning_tokens=40_000,
    )
    # 100k uncached * $2 + 400k cached * $0.5 + 10k out * $10 + 40k reasoning * $10 = $0.90
    assert calculate_cost_usd(usage, pricing) == pytest.approx(0.90, rel=1e-9)

    # Edge case: cached_tokens exceeding input_tokens must never yield negative uncached input
    skewed_usage = UsageStats(input_tokens=100_000, cached_tokens=200_000, output_tokens=0)
    assert calculate_cost_usd(skewed_usage, pricing) == pytest.approx(0.05, rel=1e-9)

    # Default cached/reasoning rates fall back to input/output rates when omitted
    simple_pricing = ModelPricing(input_per_million=3.0, output_per_million=15.0)
    simple_usage = UsageStats(
        input_tokens=1_000_000,
        cached_tokens=250_000,
        output_tokens=500_000,
        reasoning_tokens=500_000,
    )
    assert calculate_cost_usd(simple_usage, simple_pricing) == pytest.approx(18.0, rel=1e-9)


def test_stage2_compute_backoff_delay_jitter_cap_and_retry_after() -> None:
    assert compute_backoff_delay(0, base_delay=0.5, jitter=0.0) == pytest.approx(0.5)
    assert compute_backoff_delay(1, base_delay=0.5, jitter=0.0) == pytest.approx(1.0)
    assert compute_backoff_delay(2, base_delay=0.5, jitter=0.0) == pytest.approx(2.0)

    # Symmetric jitter bounds [exp*(1-j), exp*(1+j)] with deterministic rng
    assert compute_backoff_delay(
        1, base_delay=1.0, max_delay=30.0, jitter=0.25, rng=lambda: 0.0
    ) == pytest.approx(1.5)
    assert compute_backoff_delay(
        1, base_delay=1.0, max_delay=30.0, jitter=0.25, rng=lambda: 0.5
    ) == pytest.approx(2.0)
    assert compute_backoff_delay(
        1, base_delay=1.0, max_delay=30.0, jitter=0.25, rng=lambda: 1.0
    ) == pytest.approx(2.5)

    # Respects max_delay cap even with upward jitter
    assert compute_backoff_delay(
        8, base_delay=1.0, max_delay=10.0, jitter=0.25, rng=lambda: 1.0
    ) == pytest.approx(10.0)

    # Retry-After sets a floor without shrinking a larger exponential backoff
    assert compute_backoff_delay(
        0, base_delay=0.5, jitter=0.25, retry_after=4.0, rng=lambda: 0.5
    ) == pytest.approx(4.0)
    assert compute_backoff_delay(
        3, base_delay=1.0, jitter=0.0, retry_after=2.0
    ) == pytest.approx(8.0)


def test_stage2_retries_transient_429_500_with_retry_after_and_succeeds() -> None:
    sleeps: list[float] = []
    pricing = ModelPricing(
        input_per_million=1.0,
        cached_input_per_million=0.25,
        output_per_million=4.0,
    )
    transport = ScriptedTransport(
        generate_steps=[
            TransientError("rate limited", status_code=429, retry_after=3.5),
            TransientError("upstream 500", status_code=500),
            ModelResponse(
                content="Recovered!",
                finish_reason="stop",
                usage=UsageStats(input_tokens=1_000, output_tokens=500, cached_tokens=400),
            ),
        ]
    )
    client = ResilientModelClient(
        transport,
        pricing=pricing,
        max_retries=3,
        base_delay=0.5,
        jitter=0.2,
        sleep_fn=sleeps.append,
        rng=lambda: 0.5,
    )

    resp = client.complete("ping")
    assert resp.content == "Recovered!"
    assert len(transport.generate_calls) == 3
    assert sleeps == [pytest.approx(3.5), pytest.approx(1.0)]
    expected_cost = (600 * 1.0 + 400 * 0.25 + 500 * 4.0) / 1_000_000.0
    assert resp.cost_usd == pytest.approx(expected_cost)
    assert client.total_cost_usd == pytest.approx(expected_cost)


def test_stage2_transient_exhaustion_raises_without_mutating_history() -> None:
    sleeps: list[float] = []
    transport = ScriptedTransport(
        generate_steps=[
            TransientError("503 #1", status_code=503),
            TransientError("503 #2", status_code=503),
            TransientError("503 #3", status_code=503),
        ]
    )
    client = ResilientModelClient(
        transport,
        max_retries=2,
        base_delay=0.5,
        jitter=0.0,
        sleep_fn=sleeps.append,
    )

    with pytest.raises(TransientError):
        client.complete("hola")

    assert len(transport.generate_calls) == 3
    assert sleeps == [0.5, 1.0]
    assert client.history == ()
    assert client.total_cost_usd == 0.0


def test_stage2_permanent_error_400_fails_fast_without_retry() -> None:
    sleeps: list[float] = []
    transport = ScriptedTransport(
        generate_steps=[
            PermanentError("invalid schema param", status_code=400),
            ModelResponse(content="Should never run"),
        ]
    )
    client = ResilientModelClient(
        transport,
        max_retries=3,
        sleep_fn=sleeps.append,
    )

    with pytest.raises(PermanentError) as exc_info:
        client.complete("bad input")

    assert exc_info.value.status_code == 400
    assert len(transport.generate_calls) == 1
    assert sleeps == []
    assert client.history == ()


# ---------------------------------------------------------------------------
# Etapa 3: Historial Aislado & Continuación de Respuestas Truncadas
# ---------------------------------------------------------------------------


def test_stage3_multi_turn_history_immutable_and_isolated_across_calls() -> None:
    seed_history = [ModelMessage(role="user", content="prev Q"), ModelMessage(role="assistant", content="prev A")]
    transport = ScriptedTransport(
        generate_steps=[
            ModelResponse(content="Respuesta 1", usage=UsageStats(input_tokens=20, output_tokens=5)),
            ModelResponse(content="Respuesta 2", usage=UsageStats(input_tokens=40, output_tokens=7)),
        ]
    )
    client = ResilientModelClient(
        transport,
        system_prompt="Sé conciso.",
        initial_history=seed_history,
    )
    # Mutating caller's seed list must not leak into client history
    seed_history.append(ModelMessage(role="user", content="INJECTED"))
    assert len(client.history) == 3
    assert client.history[0] == ModelMessage(role="system", content="Sé conciso.")

    client.complete("Turno 1")
    turn1_snapshot = transport.generate_calls[0]["messages"]
    assert isinstance(turn1_snapshot, tuple)
    assert [m.content for m in turn1_snapshot] == ["Sé conciso.", "prev Q", "prev A", "Turno 1"]

    client.complete("Turno 2")
    turn2_snapshot = transport.generate_calls[1]["messages"]
    # Turn 1 snapshot remained completely immutable after Turn 2 executed
    assert len(turn1_snapshot) == 4
    assert [m.content for m in turn2_snapshot] == [
        "Sé conciso.",
        "prev Q",
        "prev A",
        "Turno 1",
        "Respuesta 1",
        "Turno 2",
    ]
    assert isinstance(client.history, tuple)
    assert len(client.history) == 7

    client.clear_history(keep_system=True)
    assert client.history == (ModelMessage(role="system", content="Sé conciso."),)
    client.clear_history(keep_system=False)
    assert client.history == ()


def test_stage3_auto_continuation_stitches_truncated_replies_and_aggregates_usage() -> None:
    pricing = ModelPricing(
        input_per_million=2.0,
        cached_input_per_million=0.5,
        output_per_million=8.0,
    )
    transport = ScriptedTransport(
        generate_steps=[
            ModelResponse(
                content="Paso 1: ",
                finish_reason="length",
                usage=UsageStats(input_tokens=100, output_tokens=20, cached_tokens=40),
            ),
            ModelResponse(
                content="Paso 2: ",
                finish_reason="max_tokens",
                usage=UsageStats(input_tokens=150, output_tokens=25, cached_tokens=100),
            ),
            ModelResponse(
                content="Fin.",
                finish_reason="stop",
                usage=UsageStats(input_tokens=200, output_tokens=10, cached_tokens=150),
            ),
        ]
    )
    client = ResilientModelClient(transport, pricing=pricing, max_continuations=3)

    resp = client.complete("Dame 3 pasos")
    assert resp.content == "Paso 1: Paso 2: Fin."
    assert resp.finish_reason == "stop"
    assert resp.is_truncated is False
    assert resp.continuations == 2
    assert resp.usage == UsageStats(input_tokens=450, output_tokens=55, cached_tokens=290)
    assert resp.cost_usd == pytest.approx(client.total_cost_usd)

    # Continuation prompt #2 saw stitched "Paso 1: Paso 2: " in assistant message
    cont2_messages = transport.generate_calls[2]["messages"]
    assert cont2_messages[-2] == ModelMessage(role="assistant", content="Paso 1: Paso 2: ")
    assert cont2_messages[-1].role == "user"

    # Client history hides internal continuation plumbing and keeps 1 clean turn
    assert client.history == (
        ModelMessage(role="user", content="Dame 3 pasos"),
        ModelMessage(role="assistant", content="Paso 1: Paso 2: Fin."),
    )


def test_stage3_continuation_stops_at_max_continuations_and_respects_disabled() -> None:
    transport = ScriptedTransport(
        generate_steps=[
            ModelResponse(content="A", finish_reason="length"),
            ModelResponse(content="B", finish_reason="length"),
            ModelResponse(content="C", finish_reason="length"),
            ModelResponse(content="D", finish_reason="stop"),
        ]
    )
    client = ResilientModelClient(transport, max_continuations=2)
    bounded = client.complete("Continúa mucho")
    assert bounded.content == "ABC"
    assert bounded.continuations == 2
    assert bounded.finish_reason == "length"
    assert bounded.is_truncated is True
    assert len(transport.generate_calls) == 3

    # With auto_continue=False, executes only the single initial call
    resp_single = client.complete("Sin continuar", auto_continue=False)
    assert resp_single.content == "D"
    assert len(transport.generate_calls) == 4


def test_stage3_continue_if_truncated_direct_no_op_and_continuation() -> None:
    pricing = ModelPricing(input_per_million=1.0, output_per_million=2.0)
    transport = ScriptedTransport(
        generate_steps=[
            ModelResponse(
                content="world!",
                finish_reason="stop",
                usage=UsageStats(input_tokens=30, output_tokens=5),
            )
        ]
    )
    client = ResilientModelClient(transport, pricing=pricing, max_continuations=2)

    already_done = ModelResponse(content="Complete.", finish_reason="stop")
    assert (
        client.continue_if_truncated(
            already_done,
            context_messages=[ModelMessage(role="user", content="hi")],
        )
        is already_done
    )
    assert len(transport.generate_calls) == 0

    partial = ModelResponse(
        content="Hello ",
        finish_reason="length",
        usage=UsageStats(input_tokens=10, output_tokens=2),
        cost_usd=0.000014,
    )
    completed = client.continue_if_truncated(
        partial,
        context_messages=[ModelMessage(role="user", content="say hello world")],
    )
    assert completed.content == "Hello world!"
    assert completed.continuations == 1
    assert completed.finish_reason == "stop"
    assert completed.usage == UsageStats(input_tokens=40, output_tokens=7)
    # Only the continuation call is added to client session totals
    assert client.total_usage == UsageStats(input_tokens=30, output_tokens=5)


# ---------------------------------------------------------------------------
# Etapa 4: Salida JSON Validada con Pydantic + Auto-Reprompt
# ---------------------------------------------------------------------------


class _TaskSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1)
    priority: int = Field(..., ge=1, le=5)
    tags: list[str] = Field(default_factory=list)


def test_stage4_extract_json_strips_think_and_markdown_fences() -> None:
    reply = (
        "<THINK>\n"
        'Borrador inválido {"draft": 1, broken\n'
        "</THINK>\n"
        "Primero un ejemplo bash:\n"
        "```bash\n"
        "echo '{not_json}'\n"
        "```\n"
        "Payload final:\n"
        "```json\n"
        '{"msg": "llave } y \\"comillas\\"", "ok": true}\n'
        "```"
    )
    assert extract_json_from_reply(reply) == {
        "msg": 'llave } y "comillas"',
        "ok": True,
    }

    truncated_think = '<think>Pensando {"partial": true}'
    assert strip_reasoning_blocks(truncated_think).strip() == ""
    with pytest.raises(ValueError):
        extract_json_from_reply(truncated_think)

    with pytest.raises(ValueError):
        extract_json_from_reply("Tengo 42 opciones y true confianza, sin objeto JSON.")


def test_stage4_complete_json_parses_think_and_fences_with_pydantic_validation() -> None:
    transport = ScriptedTransport(
        generate_steps=[
            ModelResponse(
                content=(
                    "<think>Considerando prioridad 99 (inválida)...</think>\n"
                    "Aquí tienes el JSON:\n"
                    "```json\n"
                    '{"title": "Deploy MP1", "priority": 2, "tags": ["api", "resilience"]}\n'
                    "```"
                ),
                usage=UsageStats(input_tokens=50, output_tokens=30),
            )
        ]
    )
    client = ResilientModelClient(transport)
    spec = client.complete_json("Crea una tarea de deploy", _TaskSpec)

    assert isinstance(spec, _TaskSpec)
    assert spec.title == "Deploy MP1"
    assert spec.priority == 2
    assert spec.tags == ["api", "resilience"]
    assert len(client.history) == 2


def test_stage4_complete_json_reprompts_on_invalid_json_or_schema_and_keeps_history_clean() -> None:
    pricing = ModelPricing(input_per_million=2.0, output_per_million=10.0)
    transport = ScriptedTransport(
        generate_steps=[
            # Attempt 1: truncated/unparseable JSON
            ModelResponse(
                content='{"title": "Broken',
                usage=UsageStats(input_tokens=100, output_tokens=10),
            ),
            # Attempt 2: valid JSON, violates Pydantic bounds & extra="forbid"
            ModelResponse(
                content='{"title": "Ship", "priority": 99, "extra_field": true}',
                usage=UsageStats(input_tokens=200, output_tokens=20),
            ),
            # Attempt 3: valid!
            ModelResponse(
                content='{"title": "Ship", "priority": 1, "tags": ["prod"]}',
                usage=UsageStats(input_tokens=300, output_tokens=25),
            ),
        ]
    )
    client = ResilientModelClient(transport, pricing=pricing, max_json_retries=2)
    spec = client.complete_json("Genera _TaskSpec", _TaskSpec)

    assert spec == _TaskSpec(title="Ship", priority=1, tags=["prod"])
    assert len(transport.generate_calls) == 3

    # Reprompt sent to attempt 3 includes the validation error and schema reference
    attempt3_messages = transport.generate_calls[2]["messages"]
    assert "priority" in attempt3_messages[-1].content
    assert "_TaskSpec" in attempt3_messages[-1].content

    # All 3 billed attempts are accounted for in session usage & cost
    assert client.total_usage == UsageStats(input_tokens=600, output_tokens=55)
    assert client.total_cost_usd == pytest.approx((600 * 2.0 + 55 * 10.0) / 1_000_000.0)

    # History contains ONLY the clean final user/assistant turn (no failed attempts leaked)
    assert len(client.history) == 2
    assert client.history[0] == ModelMessage(role="user", content="Genera _TaskSpec")
    assert _TaskSpec.model_validate_json(client.history[1].content) == spec


def test_stage4_complete_json_exhausts_retries_raises_structured_error_without_history_leak() -> None:
    pricing = ModelPricing(input_per_million=1.0, output_per_million=5.0)
    transport = ScriptedTransport(
        generate_steps=[
            ModelResponse(content="Turn 1 OK", usage=UsageStats(input_tokens=50, output_tokens=10)),
            ModelResponse(content="No JSON here", usage=UsageStats(input_tokens=80, output_tokens=10)),
            ModelResponse(content='{"title": "", "priority": 10}', usage=UsageStats(input_tokens=120, output_tokens=10)),
        ]
    )
    client = ResilientModelClient(transport, pricing=pricing, max_json_retries=1)
    client.complete("Hola")

    with pytest.raises(StructuredValidationError) as exc_info:
        client.complete_json("Dame JSON", _TaskSpec)

    err = exc_info.value
    assert err.attempts == 2
    assert err.last_raw_text == '{"title": "", "priority": 10}'
    assert err.last_error != ""

    # Turn 1 stays intact; failed complete_json did NOT pollute history
    assert client.history == (
        ModelMessage(role="user", content="Hola"),
        ModelMessage(role="assistant", content="Turn 1 OK"),
    )
    # Billing still accounts for all 3 transport calls made
    assert client.total_usage == UsageStats(input_tokens=250, output_tokens=30)
    assert client.total_cost_usd == pytest.approx((250 * 1.0 + 30 * 5.0) / 1_000_000.0)


# ---------------------------------------------------------------------------
# Etapa 5: Streaming SSE con Chunks Partidos, UTF-8, Truncamiento & Retries
# ---------------------------------------------------------------------------


def test_stage5_iter_sse_events_handles_split_lines_utf8_comments_and_done() -> None:
    # Emoji "🚀" is 4 UTF-8 bytes (\xf0\x9f\x9a\x80); split right in the middle across chunks
    rocket = "🚀".encode()
    raw_chunks: list[bytes | str] = [
        b": keep-alive\r\nevent: content_block_delta\r\n",
        b'data: {"choices":[{"delta":{"content":"Hola ',
        rocket[:2],
        rocket[2:] + b'"}}]}\n\n',
        'data: {"delta":{"text":"!"}}\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}],'
        '"usage":{"prompt_tokens":120,"completion_tokens":15,"prompt_tokens_details":{"cached_tokens":80}}}\n',
        b"data: [DONE]\n\n",
        b'data: {"delta":"SHOULD_BE_IGNORED_AFTER_DONE"}\n\n',
    ]

    events = list(iter_sse_events(raw_chunks))
    assert "".join(e.delta for e in events) == "Hola 🚀!"
    assert events[-1].is_done is True
    usage_events = [e for e in events if e.usage is not None]
    assert len(usage_events) == 1
    assert usage_events[0].usage == UsageStats(input_tokens=120, output_tokens=15, cached_tokens=80)
    assert usage_events[0].finish_reason == "stop"

    # Valid final data line lacking trailing newline / [DONE] is flushed cleanly
    no_newline_events = list(iter_sse_events(['data: {"text":"tail"}']))
    assert [e.delta for e in no_newline_events] == ["tail"]

    # Truncated mid-JSON SSE line raises ValueError
    with pytest.raises(ValueError):
        list(iter_sse_events([b'data: {"delta": "ab']))


def test_stage5_stream_text_assembles_chunks_auto_continues_and_tracks_cost() -> None:
    pricing = ModelPricing(
        input_per_million=2.0,
        cached_input_per_million=0.5,
        output_per_million=10.0,
    )
    leg1_chunks = [
        b'data: {"choices":[{"delta":{"content":"Pri"}}]}\r\n',
        b'data: {"choices":[{"delta":{"content":"mera "}}]}\n',
        b'data: {"choices":[{"delta":{},"finish_reason":"length"}],'
        b'"usage":{"input_tokens":1000,"cached_tokens":600,"output_tokens":100}}\n',
        b"data: [DONE]\n",
    ]
    leg2_chunks = [
        b'data: {"delta":{"text":"parte"}}',
        b'\ndata: {"finish_reason":"stop","usage":{"input_tokens":1200,"cached_tokens":900,"output_tokens":50}}\n',
        b"data: [DONE]\n",
    ]

    transport = ScriptedTransport(stream_steps=[leg1_chunks, leg2_chunks])
    client = ResilientModelClient(transport, pricing=pricing, max_continuations=2)

    streamed = list(client.stream_text("Cuenta algo"))
    assert streamed == ["Pri", "mera ", "parte"]
    assert len(transport.stream_calls) == 2

    last = client.last_response
    assert last is not None
    assert last.content == "Primera parte"
    assert last.continuations == 1
    assert last.finish_reason == "stop"
    assert last.usage == UsageStats(input_tokens=2200, cached_tokens=1500, output_tokens=150)

    expected_cost = ((700 * 2.0) + (1500 * 0.5) + (150 * 10.0)) / 1_000_000.0
    assert client.total_cost_usd == pytest.approx(expected_cost)
    assert client.history == (
        ModelMessage(role="user", content="Cuenta algo"),
        ModelMessage(role="assistant", content="Primera parte"),
    )


def test_stage5_stream_text_retries_initial_transient_error_and_aborts_cleanly_on_stream_error() -> None:
    sleeps: list[float] = []

    def broken_mid_stream(
        _messages: Sequence[Any], _model: str, _max_tokens: int, _temperature: float
    ) -> Iterable[bytes]:
        yield b'data: {"delta":"partial "}\n'
        yield b'data: {"delta":"truncated'  # malformed JSON at EOF

    transport = ScriptedTransport(
        stream_steps=[
            TransientError("429 before stream", status_code=429, retry_after=1.5),
            [b'data: {"delta":"OK"}\n', b"data: [DONE]\n"],
            broken_mid_stream,
        ]
    )
    client = ResilientModelClient(
        transport,
        max_retries=2,
        sleep_fn=sleeps.append,
    )

    assert "".join(client.stream_text("Hola")) == "OK"
    assert sleeps == [1.5]
    assert len(client.history) == 2

    # Error mid-stream raises ValueError and must NOT commit partial text to history
    gen = client.stream_text("Falla a mitad")
    assert next(gen) == "partial "
    with pytest.raises(ValueError):
        list(gen)

    assert client.history == (
        ModelMessage(role="user", content="Hola"),
        ModelMessage(role="assistant", content="OK"),
    )
