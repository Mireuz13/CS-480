"""MP1 (Proyecto 08): Build a Model Client (`mp01_model_client`).

Semana: week_01_model_apis | Alcance: 27 pasos · ~2h
Implementa las funciones y los métodos de `ResilientModelClient` por etapas,
respetando los tipos e invariantes especificados en `README.md`.

Ejecuta:
    uv run pytest week_01_model_apis/mp01_model_client/ -v -m "not live"
"""
from __future__ import annotations

import math
import random
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel

Role = Literal["system", "user", "assistant", "tool"]
ModelT = TypeVar("ModelT", bound=BaseModel)

VALID_ROLES: frozenset[str] = frozenset({"system", "user", "assistant", "tool"})
TRUNCATED_FINISH_REASONS: frozenset[str] = frozenset({"length", "max_tokens"})
DEFAULT_CONTINUATION_PROMPT: str = (
    "Continue exactly where you left off without repeating prior text."
)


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


# ---------------------------------------------------------------------------
# Etapa 2: Cálculo de Costos y Backoff Exponencial con Jitter
# ---------------------------------------------------------------------------


def calculate_cost_usd(usage: UsageStats, pricing: ModelPricing) -> float:
    """Calcula el costo exacto en USD a partir de `usage` y tarifas por 1M tokens.

    Reglas:
    - `uncached_input = max(0, usage.input_tokens - usage.cached_tokens)`
    - `cached_input = min(usage.cached_tokens, usage.input_tokens)`
    - Usa `pricing.effective_cached_input_per_million` y `pricing.effective_reasoning_per_million`.
    - Divide entre `1_000_000.0` (no `1_000`).
    """
    raise NotImplementedError("TODO (Etapa 2): Implementa calculate_cost_usd en starter.py")


def compute_backoff_delay(
    attempt: int,
    *,
    base_delay: float = 0.5,
    max_delay: float = 30.0,
    jitter: float = 0.25,
    retry_after: float | None = None,
    rng: Callable[[], float] = random.random,
) -> float:
    """Calcula el delay en segundos con exponential backoff, jitter y `Retry-After`.

    Reglas:
    - Valida `attempt >= 0`, `base_delay >= 0`, `max_delay >= 0`, `0.0 <= jitter <= 1.0`.
    - `exp_delay = min(max_delay, base_delay * (2 ** attempt))`
    - Jitter simétrico: `factor = 1.0 + jitter * (2.0 * rng() - 1.0)` (acotado a `[0.0, max_delay]`).
    - Si `retry_after is not None`, retorna `max(jittered, float(retry_after))`.
    """
    raise NotImplementedError("TODO (Etapa 2): Implementa compute_backoff_delay en starter.py")


# ---------------------------------------------------------------------------
# Etapa 4: Extracción Determinista de JSON desde Respuestas LLM
# ---------------------------------------------------------------------------


def strip_reasoning_blocks(text: str) -> str:
    """Elimina bloques `<think>...</think>` cerrados o truncados al final."""
    raise NotImplementedError("TODO (Etapa 4): Implementa strip_reasoning_blocks en starter.py")


def extract_json_from_reply(reply: str) -> dict[str, Any] | list[Any]:
    """Extrae el primer `dict` o `list` JSON válido desde una respuesta LLM.

    Prioridad:
    1. Elimina bloques `<think>...</think>` usando `strip_reasoning_blocks`.
    2. Intenta parsear bloques cercados Markdown (```json ... ``` o ``` ... ```) en orden.
    3. Escanea el texto limpio con `json.JSONDecoder().raw_decode`.
    4. Si no hay ningún `dict` o `list` válido, lanza `ValueError`.
    """
    raise NotImplementedError("TODO (Etapa 4): Implementa extract_json_from_reply en starter.py")


# ---------------------------------------------------------------------------
# Etapa 5: Ensamblaje Incremental de Streams SSE
# ---------------------------------------------------------------------------


def iter_sse_events(chunks: Iterable[str | bytes]) -> Iterator[StreamEvent]:
    """Decodifica y ensambla chunks parciales SSE en una secuencia de `StreamEvent`.

    Debe soportar:
    - Chunks `bytes` con secuencias UTF-8 multibyte partidas entre chunks.
    - Líneas SSE partidas entre chunks o múltiples eventos en un mismo chunk (`\\r\\n` y `\\n`).
    - Comentarios (`: ...`), líneas en blanco y cabeceras no-`data:` ignoradas.
    - Formatos OpenAI (`choices[0].delta.content`, `choices[0].finish_reason`, `usage`),
      Anthropic (`delta.text`, `stop_reason`) y simplificado (`delta`/`text`).
    - Marcador `data: [DONE]` deteniendo el iterador.
    - Flush de la última línea si el stream termina sin `\\n` final; `ValueError` si el JSON
      está corrupto o truncado.
    """
    raise NotImplementedError("TODO (Etapa 5): Implementa iter_sse_events en starter.py")


# ---------------------------------------------------------------------------
# Etapas 1–5: Cliente Resiliente
# ---------------------------------------------------------------------------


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
        raise NotImplementedError("TODO (Etapa 3): Implementa history en starter.py")

    @property
    def total_usage(self) -> UsageStats:
        """Retorna el acumulado de tokens consumidos en toda la sesión."""
        raise NotImplementedError("TODO (Etapa 2): Implementa total_usage en starter.py")

    @property
    def total_cost_usd(self) -> float:
        """Retorna el costo total acumulado en USD en toda la sesión."""
        raise NotImplementedError("TODO (Etapa 2): Implementa total_cost_usd en starter.py")

    @property
    def last_response(self) -> ModelResponse | None:
        """Retorna el último `ModelResponse` completado por el cliente."""
        raise NotImplementedError("TODO (Etapa 3): Implementa last_response en starter.py")

    def clear_history(self, *, keep_system: bool = True) -> None:
        """Limpia el historial de conversación manteniendo intacto el medidor de costos."""
        raise NotImplementedError("TODO (Etapa 3): Implementa clear_history en starter.py")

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
        """Continúa automáticamente si `response.is_truncated`, hasta `max_continuations` veces."""
        raise NotImplementedError(
            "TODO (Etapa 3): Implementa continue_if_truncated en starter.py"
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
        raise NotImplementedError("TODO (Etapa 3): Implementa complete en starter.py")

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
        raise NotImplementedError("TODO (Etapa 4): Implementa complete_json en starter.py")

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
        raise NotImplementedError("TODO (Etapa 5): Implementa stream_text en starter.py")
