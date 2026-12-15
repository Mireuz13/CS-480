"""Solución de referencia para MP1 (Proyecto 08): Build a Model Client.

Implementa un cliente LLM resiliente de producción con:
- Modelos inmutables de mensajes, uso de tokens, tarifas y eventos SSE.
- Transporte desacoplado (`ModelTransport` Protocol) síncrono y streaming.
- Retries con exponential backoff + jitter y respeto por `Retry-After`.
- Historial conversacional aislado (sin mutación compartida ni fugas en fallo).
- Auto-continuación de respuestas truncadas (`finish_reason` en `length`/`max_tokens`).
- Extracción y validación Pydantic de JSON con re-prompting correctivo.
- Ensamblaje SSE incremental con soporte para líneas partidas y UTF-8 multibyte.
"""
from __future__ import annotations

import codecs
import json
import math
import random
import re
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, TypeVar, cast

from pydantic import BaseModel, ValidationError

Role = Literal["system", "user", "assistant", "tool"]
ModelT = TypeVar("ModelT", bound=BaseModel)

VALID_ROLES: frozenset[str] = frozenset({"system", "user", "assistant", "tool"})
TRUNCATED_FINISH_REASONS: frozenset[str] = frozenset({"length", "max_tokens"})
DEFAULT_CONTINUATION_PROMPT: str = (
    "Continue exactly where you left off without repeating prior text."
)

_CLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*?</think\s*>", re.IGNORECASE | re.DOTALL)
_UNCLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*\Z", re.IGNORECASE | re.DOTALL)
_FENCED_BLOCK_RE = re.compile(r"```(?:json|JSON)?[ \t]*\r?\n?(.*?)```", re.DOTALL)


class ModelClientError(Exception):
    """Excepción base para errores del cliente de modelos."""


class TransientError(ModelClientError):
    """Error transitorio apto para reintentos (ej. HTTP 429, 500, 502, 503, timeouts)."""

    status_code: int | None
    retry_after: float | None

    def __init__(
        self,
        message: str = "",
        *,
        status_code: int | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


class PermanentError(ModelClientError):
    """Error permanente no recuperable mediante reintentos (ej. HTTP 400, 401, 403, 404)."""

    status_code: int | None

    def __init__(self, message: str = "", *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class StructuredValidationError(ModelClientError):
    """Error lanzado cuando la extracción o validación Pydantic falla tras agotar reintentos."""

    attempts: int
    last_raw_text: str
    last_error: str

    def __init__(
        self,
        message: str = "",
        *,
        attempts: int = 0,
        last_raw_text: str = "",
        last_error: str = "",
    ) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.last_raw_text = last_raw_text
        self.last_error = last_error


def _require_non_neg_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"`{name}` must be a non-negative integer, got {value!r}.")
    return value


def _require_non_neg_float(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"`{name}` must be a finite non-negative number, got {value!r}.")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        raise ValueError(f"`{name}` must be a finite non-negative number, got {value!r}.")
    return numeric


@dataclass(frozen=True, slots=True)
class ModelMessage:
    """Mensaje inmutable dentro de una conversación multi-turno."""

    role: Role
    content: str
    name: str | None = None

    def __post_init__(self) -> None:
        if self.role not in VALID_ROLES:
            raise ValueError(f"Invalid role {self.role!r}; expected one of {sorted(VALID_ROLES)}.")
        if not isinstance(self.content, str):
            raise ValueError("`content` must be a string.")
        if self.name is not None and (not isinstance(self.name, str) or not self.name.strip()):
            raise ValueError("`name` must be None or a non-empty string.")

    def to_dict(self) -> dict[str, Any]:
        """Serializa el mensaje al formato estándar de APIs de chat."""
        payload: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.name is not None:
            payload["name"] = self.name
        return payload


@dataclass(frozen=True, slots=True)
class UsageStats:
    """Conteo de tokens de una llamada o sesión acumulada.

    Nota: `input_tokens` incluye los `cached_tokens`, siguiendo la convención de
    OpenAI/Gemini para evitar doble cobro al calcular costos.
    """

    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0

    def __post_init__(self) -> None:
        _require_non_neg_int(self.input_tokens, "input_tokens")
        _require_non_neg_int(self.output_tokens, "output_tokens")
        _require_non_neg_int(self.cached_tokens, "cached_tokens")
        _require_non_neg_int(self.reasoning_tokens, "reasoning_tokens")

    @property
    def uncached_input_tokens(self) -> int:
        """Tokens de entrada no cacheados (`max(0, input_tokens - cached_tokens)`)."""
        return max(0, self.input_tokens - self.cached_tokens)

    @property
    def total_tokens(self) -> int:
        """Total de tokens facturables (`input_tokens + output_tokens + reasoning_tokens`)."""
        return self.input_tokens + self.output_tokens + self.reasoning_tokens

    def __add__(self, other: UsageStats) -> UsageStats:
        if not isinstance(other, UsageStats):
            return NotImplemented
        return UsageStats(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cached_tokens=self.cached_tokens + other.cached_tokens,
            reasoning_tokens=self.reasoning_tokens + other.reasoning_tokens,
        )


@dataclass(frozen=True, slots=True)
class ModelPricing:
    """Tarifas en USD por 1,000,000 tokens."""

    input_per_million: float
    output_per_million: float
    cached_input_per_million: float | None = None
    reasoning_per_million: float | None = None

    def __post_init__(self) -> None:
        _require_non_neg_float(self.input_per_million, "input_per_million")
        _require_non_neg_float(self.output_per_million, "output_per_million")
        if self.cached_input_per_million is not None:
            _require_non_neg_float(self.cached_input_per_million, "cached_input_per_million")
        if self.reasoning_per_million is not None:
            _require_non_neg_float(self.reasoning_per_million, "reasoning_per_million")

    @property
    def effective_cached_input_per_million(self) -> float:
        """Tarifa aplicada a tokens cacheados (por defecto igual a `input_per_million`)."""
        if self.cached_input_per_million is not None:
            return float(self.cached_input_per_million)
        return float(self.input_per_million)

    @property
    def effective_reasoning_per_million(self) -> float:
        """Tarifa aplicada a reasoning tokens (por defecto igual a `output_per_million`)."""
        if self.reasoning_per_million is not None:
            return float(self.reasoning_per_million)
        return float(self.output_per_million)


@dataclass(frozen=True, slots=True)
class ModelResponse:
    """Respuesta completa normalizada de una llamada (con posibles continuaciones)."""

    content: str
    model: str = ""
    finish_reason: str = "stop"
    usage: UsageStats = field(default_factory=UsageStats)
    continuations: int = 0
    cost_usd: float = 0.0
    raw_id: str | None = None

    @property
    def is_truncated(self) -> bool:
        """Indica si la generación fue cortada por límite de tokens."""
        return self.finish_reason in TRUNCATED_FINISH_REASONS


@dataclass(frozen=True, slots=True)
class StreamEvent:
    """Evento normalizado emitido al consumir un stream SSE."""

    delta: str = ""
    finish_reason: str | None = None
    usage: UsageStats | None = None
    is_done: bool = False
    raw: dict[str, Any] | None = None


class ModelTransport(Protocol):
    """Protocolo de transporte desacoplado para completados síncronos y streaming SSE."""

    def generate(
        self,
        messages: Sequence[ModelMessage],
        *,
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> ModelResponse:
        """Ejecuta una llamada síncrona al proveedor y retorna un `ModelResponse`."""
        ...

    def stream(
        self,
        messages: Sequence[ModelMessage],
        *,
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> Iterable[str | bytes]:
        """Retorna un iterable de chunks crudos SSE (`str` o `bytes`)."""
        ...


def calculate_cost_usd(usage: UsageStats, pricing: ModelPricing) -> float:
    """Calcula el costo exacto en USD a partir de `usage` y tarifas por 1M tokens."""
    uncached_input = usage.uncached_input_tokens
    cached_input = min(usage.cached_tokens, usage.input_tokens)
    total = (
        uncached_input * float(pricing.input_per_million)
        + cached_input * pricing.effective_cached_input_per_million
        + usage.output_tokens * float(pricing.output_per_million)
        + usage.reasoning_tokens * pricing.effective_reasoning_per_million
    ) / 1_000_000.0
    return total


def compute_backoff_delay(
    attempt: int,
    *,
    base_delay: float = 0.5,
    max_delay: float = 30.0,
    jitter: float = 0.25,
    retry_after: float | None = None,
    rng: Callable[[], float] = random.random,
) -> float:
    """Calcula el tiempo de espera en segundos con exponential backoff, jitter y `Retry-After`."""
    _require_non_neg_int(attempt, "attempt")
    base = _require_non_neg_float(base_delay, "base_delay")
    cap = _require_non_neg_float(max_delay, "max_delay")
    jit = _require_non_neg_float(jitter, "jitter")
    if jit > 1.0:
        raise ValueError(f"`jitter` must be between 0.0 and 1.0, got {jitter!r}.")
    if retry_after is not None:
        _require_non_neg_float(retry_after, "retry_after")

    exp_delay: float = min(cap, base * (2.0**attempt))
    if jit == 0.0:
        jittered = exp_delay
    else:
        rand_unit = float(rng())
        rand_unit = max(0.0, min(1.0, rand_unit))
        factor = 1.0 + jit * (2.0 * rand_unit - 1.0)
        jittered = min(cap, max(0.0, exp_delay * factor))

    if retry_after is not None:
        return max(jittered, float(retry_after))
    return jittered


def strip_reasoning_blocks(text: str) -> str:
    """Elimina bloques `<think>...</think>` cerrados o truncados al final."""
    without_closed = _CLOSED_THINK_RE.sub("", text)
    return _UNCLOSED_THINK_RE.sub("", without_closed)


def _scan_first_json_container(candidate: str) -> dict[str, Any] | list[Any] | None:
    """Escanea `candidate` buscando el primer `dict` o `list` JSON válido."""
    decoder = json.JSONDecoder()
    idx = 0
    length = len(candidate)
    while idx < length:
        if candidate[idx] in ("{", "["):
            try:
                parsed, _ = decoder.raw_decode(candidate, idx)
            except json.JSONDecodeError:
                pass
            else:
                if isinstance(parsed, dict):
                    return cast(dict[str, Any], parsed)
                if isinstance(parsed, list):
                    return cast(list[Any], parsed)
        idx += 1
    return None


def extract_json_from_reply(reply: str) -> dict[str, Any] | list[Any]:
    """Extrae el primer `dict` o `list` JSON válido desde una respuesta LLM."""
    if not isinstance(reply, str) or not reply.strip():
        raise ValueError("Model reply is empty or not a valid string.")

    cleaned = strip_reasoning_blocks(reply).strip()
    if not cleaned:
        raise ValueError("Model reply contained only reasoning blocks and no JSON payload.")

    for match in _FENCED_BLOCK_RE.finditer(cleaned):
        block_body = match.group(1).strip()
        if not block_body:
            continue
        try:
            direct = json.loads(block_body)
        except json.JSONDecodeError:
            found = _scan_first_json_container(block_body)
            if found is not None:
                return found
        else:
            if isinstance(direct, dict):
                return cast(dict[str, Any], direct)
            if isinstance(direct, list):
                return cast(list[Any], direct)

    found = _scan_first_json_container(cleaned)
    if found is not None:
        return found

    raise ValueError("No valid JSON object or array found in model reply.")


def _extract_delta_text(event: dict[str, Any]) -> str:
    choices = event.get("choices")
    if isinstance(choices, list) and choices:
        first_choice = choices[0]
        if isinstance(first_choice, dict):
            delta = first_choice.get("delta")
            if isinstance(delta, dict):
                content = delta.get("content")
                if isinstance(content, str):
                    return content

    delta_field = event.get("delta")
    if isinstance(delta_field, dict):
        text = delta_field.get("text")
        if isinstance(text, str):
            return text
    elif isinstance(delta_field, str):
        return delta_field

    direct_text = event.get("text")
    if isinstance(direct_text, str):
        return direct_text

    return ""


def _extract_finish_reason(event: dict[str, Any]) -> str | None:
    choices = event.get("choices")
    if isinstance(choices, list) and choices:
        first_choice = choices[0]
        if isinstance(first_choice, dict):
            reason = first_choice.get("finish_reason")
            if isinstance(reason, str) and reason:
                return reason

    for key in ("finish_reason", "stop_reason"):
        val = event.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def _read_int_field(mapping: dict[str, Any], *keys: str) -> int | None:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            raw = mapping[key]
            if isinstance(raw, bool) or not isinstance(raw, int):
                raise ValueError(f"Expected integer usage field `{key}`, got {raw!r}.")
            return raw
    return None


def _parse_usage_dict(raw_usage: dict[str, Any]) -> UsageStats:
    input_tokens = _read_int_field(raw_usage, "input_tokens", "prompt_tokens") or 0
    output_tokens = _read_int_field(raw_usage, "output_tokens", "completion_tokens") or 0

    cached_tokens = _read_int_field(raw_usage, "cached_tokens", "cache_read_input_tokens")
    if cached_tokens is None:
        for detail_key in ("prompt_tokens_details", "input_tokens_details"):
            details = raw_usage.get(detail_key)
            if isinstance(details, dict):
                cached_tokens = _read_int_field(details, "cached_tokens")
                if cached_tokens is not None:
                    break
    if cached_tokens is None:
        cached_tokens = 0

    reasoning_tokens = _read_int_field(raw_usage, "reasoning_tokens")
    if reasoning_tokens is None:
        for detail_key in ("completion_tokens_details", "output_tokens_details"):
            details = raw_usage.get(detail_key)
            if isinstance(details, dict):
                reasoning_tokens = _read_int_field(details, "reasoning_tokens")
                if reasoning_tokens is not None:
                    break
    if reasoning_tokens is None:
        reasoning_tokens = 0

    return UsageStats(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_tokens=cached_tokens,
        reasoning_tokens=reasoning_tokens,
    )


def _parse_sse_line(line: str) -> StreamEvent | None:
    if not line or line.startswith(":") or not line.startswith("data:"):
        return None

    payload_str = line[5:].strip()
    if not payload_str:
        return None
    if payload_str == "[DONE]":
        return StreamEvent(is_done=True)

    try:
        parsed = json.loads(payload_str)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON in SSE data line: {payload_str!r}") from exc

    if not isinstance(parsed, dict):
        raise ValueError(f"SSE JSON payload must be an object, got {type(parsed).__name__}.")

    parsed_dict = cast(dict[str, Any], parsed)
    raw_usage = parsed_dict.get("usage")
    usage = _parse_usage_dict(raw_usage) if isinstance(raw_usage, dict) else None

    return StreamEvent(
        delta=_extract_delta_text(parsed_dict),
        finish_reason=_extract_finish_reason(parsed_dict),
        usage=usage,
        is_done=False,
        raw=parsed_dict,
    )


def iter_sse_events(chunks: Iterable[str | bytes]) -> Iterator[StreamEvent]:
    """Decodifica y ensambla chunks parciales SSE en una secuencia de `StreamEvent`."""
    decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")
    buffer = ""

    for chunk in chunks:
        if isinstance(chunk, bytes):
            text = decoder.decode(chunk, final=False)
        elif isinstance(chunk, str):
            text = chunk
        else:
            raise TypeError(f"SSE chunk must be str or bytes, got {type(chunk).__name__}.")

        buffer += text
        while "\n" in buffer:
            raw_line, buffer = buffer.split("\n", 1)
            event = _parse_sse_line(raw_line.rstrip("\r"))
            if event is None:
                continue
            yield event
            if event.is_done:
                return

    tail = decoder.decode(b"", final=True)
    buffer += tail
    final_line = buffer.rstrip("\r")
    if final_line:
        event = _parse_sse_line(final_line)
        if event is not None:
            yield event


def _merge_stream_usage(current: UsageStats, incoming: UsageStats) -> UsageStats:
    return UsageStats(
        input_tokens=max(current.input_tokens, incoming.input_tokens),
        output_tokens=max(current.output_tokens, incoming.output_tokens),
        cached_tokens=max(current.cached_tokens, incoming.cached_tokens),
        reasoning_tokens=max(current.reasoning_tokens, incoming.reasoning_tokens),
    )


class ResilientModelClient:
    """Cliente de modelos de producción con retries, historial aislado, JSON validado y SSE."""

    def __init__(
        self,
        transport: ModelTransport,
        *,
        model: str = "gpt-4o-mini",
        pricing: ModelPricing | None = None,
        system_prompt: str | None = None,
        initial_history: Sequence[ModelMessage] | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        max_retries: int = 3,
        base_delay: float = 0.5,
        max_delay: float = 30.0,
        jitter: float = 0.25,
        max_continuations: int = 3,
        max_json_retries: int = 2,
        sleep_fn: Callable[[float], None] = time.sleep,
        rng: Callable[[], float] = random.random,
    ) -> None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("`model` must be a non-empty string.")
        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens <= 0:
            raise ValueError(f"`max_tokens` must be an integer > 0, got {max_tokens!r}.")
        if isinstance(temperature, bool) or not isinstance(temperature, (int, float)):
            raise ValueError(f"`temperature` must be a finite number, got {temperature!r}.")
        temp_val = float(temperature)
        if not math.isfinite(temp_val) or temp_val < 0.0:
            raise ValueError(f"`temperature` must be >= 0.0, got {temperature!r}.")

        _require_non_neg_int(max_retries, "max_retries")
        _require_non_neg_float(base_delay, "base_delay")
        _require_non_neg_float(max_delay, "max_delay")
        jit_val = _require_non_neg_float(jitter, "jitter")
        if jit_val > 1.0:
            raise ValueError(f"`jitter` must be between 0.0 and 1.0, got {jitter!r}.")
        _require_non_neg_int(max_continuations, "max_continuations")
        _require_non_neg_int(max_json_retries, "max_json_retries")
        if not callable(sleep_fn):
            raise TypeError("`sleep_fn` must be callable.")
        if not callable(rng):
            raise TypeError("`rng` must be callable.")

        self._transport = transport
        self._model = model
        self._pricing = pricing
        self._max_tokens = max_tokens
        self._temperature = temp_val
        self._max_retries = max_retries
        self._base_delay = float(base_delay)
        self._max_delay = float(max_delay)
        self._jitter = jit_val
        self._max_continuations = max_continuations
        self._max_json_retries = max_json_retries
        self._sleep_fn = sleep_fn
        self._rng = rng

        history_copy: list[ModelMessage] = []
        if initial_history is not None:
            for item in initial_history:
                if not isinstance(item, ModelMessage):
                    raise TypeError("All elements of `initial_history` must be ModelMessage.")
                history_copy.append(item)

        self._system_message: ModelMessage | None = None
        if system_prompt is not None and system_prompt.strip():
            self._system_message = ModelMessage(role="system", content=system_prompt)
            if not history_copy or history_copy[0].role != "system":
                history_copy.insert(0, self._system_message)
        elif history_copy and history_copy[0].role == "system":
            self._system_message = history_copy[0]

        self._history = history_copy
        self._total_usage = UsageStats()
        self._total_cost_usd = 0.0
        self._last_response: ModelResponse | None = None

    @property
    def history(self) -> tuple[ModelMessage, ...]:
        """Retorna una instantánea inmutable del historial conversacional actual."""
        return tuple(self._history)

    @property
    def total_usage(self) -> UsageStats:
        """Retorna el acumulado de tokens consumidos en toda la sesión."""
        return self._total_usage

    @property
    def total_cost_usd(self) -> float:
        """Retorna el costo total acumulado en USD en toda la sesión."""
        return self._total_cost_usd

    @property
    def last_response(self) -> ModelResponse | None:
        """Retorna el último `ModelResponse` completado por el cliente."""
        return self._last_response

    def clear_history(self, *, keep_system: bool = True) -> None:
        """Limpia el historial de conversación manteniendo intacto el medidor de costos."""
        if keep_system and self._system_message is not None:
            self._history = [self._system_message]
        else:
            self._history = []

    def _resolve_call_params(
        self,
        model: str | None,
        max_tokens: int | None,
        temperature: float | None,
    ) -> tuple[str, int, float]:
        resolved_model = self._model if model is None else model
        if not isinstance(resolved_model, str) or not resolved_model.strip():
            raise ValueError("`model` must be a non-empty string.")
        resolved_max_tokens = self._max_tokens if max_tokens is None else max_tokens
        if (
            isinstance(resolved_max_tokens, bool)
            or not isinstance(resolved_max_tokens, int)
            or resolved_max_tokens <= 0
        ):
            raise ValueError(f"`max_tokens` must be > 0, got {resolved_max_tokens!r}.")
        resolved_temp = self._temperature if temperature is None else float(temperature)
        if not math.isfinite(resolved_temp) or resolved_temp < 0.0:
            raise ValueError(f"`temperature` must be >= 0.0, got {temperature!r}.")
        return resolved_model, resolved_max_tokens, resolved_temp

    def _record_usage(self, usage: UsageStats, fallback_cost: float = 0.0) -> float:
        cost = (
            calculate_cost_usd(usage, self._pricing)
            if self._pricing is not None
            else fallback_cost
        )
        self._total_usage = self._total_usage + usage
        self._total_cost_usd += cost
        return cost

    def _call_with_retry(self, fn: Callable[[], ModelResponse]) -> ModelResponse:
        for attempt in range(self._max_retries + 1):
            try:
                return fn()
            except TransientError as exc:
                if attempt >= self._max_retries:
                    raise
                delay = compute_backoff_delay(
                    attempt,
                    base_delay=self._base_delay,
                    max_delay=self._max_delay,
                    jitter=self._jitter,
                    retry_after=exc.retry_after,
                    rng=self._rng,
                )
                self._sleep_fn(delay)
        raise AssertionError("Unreachable")  # pragma: no cover

    def _invoke_generate(
        self,
        messages: Sequence[ModelMessage],
        *,
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> ModelResponse:
        snapshot = tuple(messages)
        raw_response = self._call_with_retry(
            lambda: self._transport.generate(
                snapshot,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        )
        step_cost = self._record_usage(raw_response.usage, fallback_cost=raw_response.cost_usd)
        return ModelResponse(
            content=raw_response.content,
            model=raw_response.model or model,
            finish_reason=raw_response.finish_reason,
            usage=raw_response.usage,
            continuations=raw_response.continuations,
            cost_usd=step_cost,
            raw_id=raw_response.raw_id,
        )

    def continue_if_truncated(
        self,
        response: ModelResponse,
        *,
        context_messages: Sequence[ModelMessage],
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
        max_continuations: int | None = None,
        continuation_prompt: str = DEFAULT_CONTINUATION_PROMPT,
    ) -> ModelResponse:
        """Continúa automáticamente si `response` fue truncada, hasta `max_continuations`."""
        limit = self._max_continuations if max_continuations is None else max_continuations
        _require_non_neg_int(limit, "max_continuations")
        if not isinstance(continuation_prompt, str) or not continuation_prompt.strip():
            raise ValueError("`continuation_prompt` must be a non-empty string.")

        if not response.is_truncated or limit == 0:
            return response

        resolved_model, resolved_max_tokens, resolved_temp = self._resolve_call_params(
            model, max_tokens, temperature
        )
        base_context = tuple(context_messages)
        parts: list[str] = [response.content]
        agg_usage = response.usage
        agg_cost = response.cost_usd
        finish_reason = response.finish_reason
        continuations_used = response.continuations
        resolved_name = response.model or resolved_model
        raw_id = response.raw_id

        for _ in range(limit):
            if finish_reason not in TRUNCATED_FINISH_REASONS:
                break
            assembled_so_far = "".join(parts)
            cont_messages = (
                *base_context,
                ModelMessage(role="assistant", content=assembled_so_far),
                ModelMessage(role="user", content=continuation_prompt),
            )
            cont_resp = self._invoke_generate(
                cont_messages,
                model=resolved_model,
                max_tokens=resolved_max_tokens,
                temperature=resolved_temp,
            )
            parts.append(cont_resp.content)
            agg_usage = agg_usage + cont_resp.usage
            agg_cost += cont_resp.cost_usd
            finish_reason = cont_resp.finish_reason
            continuations_used += 1
            if cont_resp.raw_id is not None:
                raw_id = cont_resp.raw_id

        return ModelResponse(
            content="".join(parts),
            model=resolved_name,
            finish_reason=finish_reason,
            usage=agg_usage,
            continuations=continuations_used,
            cost_usd=agg_cost,
            raw_id=raw_id,
        )

    def _generate_with_continuation(
        self,
        messages: Sequence[ModelMessage],
        *,
        model: str,
        max_tokens: int,
        temperature: float,
        auto_continue: bool,
        max_continuations: int | None,
        continuation_prompt: str,
    ) -> ModelResponse:
        initial = self._invoke_generate(
            messages,
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        if not auto_continue:
            return initial
        return self.continue_if_truncated(
            initial,
            context_messages=messages,
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            max_continuations=max_continuations,
            continuation_prompt=continuation_prompt,
        )

    def complete(
        self,
        prompt: str,
        *,
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
        auto_continue: bool = True,
        max_continuations: int | None = None,
        continuation_prompt: str = DEFAULT_CONTINUATION_PROMPT,
    ) -> ModelResponse:
        """Ejecuta un turno conversacional con retries, auto-continuación y registro de historial."""
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("`prompt` must be a non-empty string.")
        resolved_model, resolved_max_tokens, resolved_temp = self._resolve_call_params(
            model, max_tokens, temperature
        )

        user_msg = ModelMessage(role="user", content=prompt)
        request_messages = (*self._history, user_msg)
        final_resp = self._generate_with_continuation(
            request_messages,
            model=resolved_model,
            max_tokens=resolved_max_tokens,
            temperature=resolved_temp,
            auto_continue=auto_continue,
            max_continuations=max_continuations,
            continuation_prompt=continuation_prompt,
        )

        self._history.append(user_msg)
        self._history.append(ModelMessage(role="assistant", content=final_resp.content))
        self._last_response = final_resp
        return final_resp

    def complete_json(
        self,
        prompt: str,
        response_model: type[ModelT],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
        max_json_retries: int | None = None,
        max_continuations: int | None = None,
    ) -> ModelT:
        """Solicita JSON, lo extrae y valida con `response_model`, re-prompting si falla."""
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("`prompt` must be a non-empty string.")
        if not isinstance(response_model, type) or not issubclass(response_model, BaseModel):
            raise TypeError("`response_model` must be a Pydantic BaseModel subclass.")

        json_retries = self._max_json_retries if max_json_retries is None else max_json_retries
        _require_non_neg_int(json_retries, "max_json_retries")
        resolved_model, resolved_max_tokens, resolved_temp = self._resolve_call_params(
            model, max_tokens, temperature
        )

        user_msg = ModelMessage(role="user", content=prompt)
        working_messages: list[ModelMessage] = [*self._history, user_msg]
        schema_json = json.dumps(response_model.model_json_schema(), ensure_ascii=False)

        last_raw_text = ""
        last_error = ""
        total_attempts = 1 + json_retries

        for attempt in range(total_attempts):
            resp = self._generate_with_continuation(
                working_messages,
                model=resolved_model,
                max_tokens=resolved_max_tokens,
                temperature=resolved_temp,
                auto_continue=True,
                max_continuations=max_continuations,
                continuation_prompt=DEFAULT_CONTINUATION_PROMPT,
            )
            last_raw_text = resp.content
            try:
                parsed = extract_json_from_reply(resp.content)
                validated = response_model.model_validate(parsed)
            except (ValueError, ValidationError) as exc:
                last_error = str(exc)
                if attempt >= json_retries:
                    raise StructuredValidationError(
                        f"Failed to validate {response_model.__name__} after "
                        f"{total_attempts} attempts: {last_error}",
                        attempts=total_attempts,
                        last_raw_text=last_raw_text,
                        last_error=last_error,
                    ) from exc

                reprompt = (
                    f"Your previous response could not be parsed or validated against schema "
                    f"{response_model.__name__}.\n"
                    f"Error: {last_error}\n"
                    f"Return ONLY valid JSON matching schema: {schema_json}"
                )
                working_messages.append(ModelMessage(role="assistant", content=resp.content))
                working_messages.append(ModelMessage(role="user", content=reprompt))
            else:
                self._history.append(user_msg)
                self._history.append(
                    ModelMessage(role="assistant", content=validated.model_dump_json())
                )
                self._last_response = resp
                return validated

        raise AssertionError("Unreachable")  # pragma: no cover

    def stream_text(
        self,
        prompt: str,
        *,
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
        auto_continue: bool = True,
        max_continuations: int | None = None,
        continuation_prompt: str = DEFAULT_CONTINUATION_PROMPT,
    ) -> Iterator[str]:
        """Consume un stream SSE en tiempo real, soportando chunks partidos y auto-continuación."""
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("`prompt` must be a non-empty string.")
        if not isinstance(continuation_prompt, str) or not continuation_prompt.strip():
            raise ValueError("`continuation_prompt` must be a non-empty string.")
        cont_limit = self._max_continuations if max_continuations is None else max_continuations
        _require_non_neg_int(cont_limit, "max_continuations")
        resolved_model, resolved_max_tokens, resolved_temp = self._resolve_call_params(
            model, max_tokens, temperature
        )

        user_msg = ModelMessage(role="user", content=prompt)
        base_messages = (*self._history, user_msg)

        def _iterate() -> Iterator[str]:
            assembled_parts: list[str] = []
            turn_usage = UsageStats()
            turn_cost = 0.0
            final_finish_reason = "stop"
            continuations_used = 0
            effective_limit = cont_limit if auto_continue else 0

            for leg in range(effective_limit + 1):
                if leg == 0:
                    request_messages: tuple[ModelMessage, ...] = base_messages
                else:
                    continuations_used += 1
                    request_messages = (
                        *base_messages,
                        ModelMessage(role="assistant", content="".join(assembled_parts)),
                        ModelMessage(role="user", content=continuation_prompt),
                    )

                leg_usage = UsageStats()
                leg_finish_reason: str | None = None

                for attempt in range(self._max_retries + 1):
                    emitted_any_delta = False
                    leg_usage = UsageStats()
                    leg_finish_reason = None
                    try:
                        raw_chunks = self._transport.stream(
                            request_messages,
                            model=resolved_model,
                            max_tokens=resolved_max_tokens,
                            temperature=resolved_temp,
                        )
                        for event in iter_sse_events(raw_chunks):
                            if event.usage is not None:
                                leg_usage = _merge_stream_usage(leg_usage, event.usage)
                            if event.finish_reason is not None:
                                leg_finish_reason = event.finish_reason
                            if event.delta:
                                emitted_any_delta = True
                                assembled_parts.append(event.delta)
                                yield event.delta
                        break
                    except TransientError as exc:
                        if emitted_any_delta or attempt >= self._max_retries:
                            raise
                        delay = compute_backoff_delay(
                            attempt,
                            base_delay=self._base_delay,
                            max_delay=self._max_delay,
                            jitter=self._jitter,
                            retry_after=exc.retry_after,
                            rng=self._rng,
                        )
                        self._sleep_fn(delay)

                leg_cost = self._record_usage(leg_usage)
                turn_usage = turn_usage + leg_usage
                turn_cost += leg_cost
                final_finish_reason = leg_finish_reason or "stop"

                if not auto_continue or final_finish_reason not in TRUNCATED_FINISH_REASONS:
                    break

            full_content = "".join(assembled_parts)
            self._history.append(user_msg)
            self._history.append(ModelMessage(role="assistant", content=full_content))
            self._last_response = ModelResponse(
                content=full_content,
                model=resolved_model,
                finish_reason=final_finish_reason,
                usage=turn_usage,
                continuations=continuations_used,
                cost_usd=turn_cost,
            )

        return _iterate()
