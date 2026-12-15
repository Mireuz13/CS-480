"""Solución de referencia para MP2 (Proyecto 04): Make the Prompt Earn Its Tokens.

Implementa el pipeline completo de Context Engineering y Prompt Caching:
1. Estimación determinista de tokens (incluyendo overhead de chat y UTF-8 multibyte)
   y simulador LRU de KV/Prompt Cache por coincidencia exacta de prefijos.
2. Recorte y compactación de historial preservando `system_prompt`, atomicidad de
   grupos `[assistant(tool_calls) + tools]` y memoria estructurada de decisiones.
3. Selección dinámica few-shot (knapsack sin bloqueo) y posicionamiento en extremos
   anti-*Lost in the Middle* (`[1, 3, ..., 4, 2]`) calibrado con Liu et al. (2023).
4. Compilador end-to-end `PromptOptimizer` (`PromptCompiler`) bajo presupuesto duro.
"""
from __future__ import annotations

import copy
import json
import math
import re
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]
SegmentKind = Literal[
    "system",
    "tools",
    "few_shot",
    "memory",
    "history",
    "documents",
    "metadata",
    "query",
]

VALID_ROLES: frozenset[str] = frozenset({"system", "user", "assistant", "tool"})
VALID_SEGMENT_KINDS: frozenset[str] = frozenset(
    {"system", "tools", "few_shot", "memory", "history", "documents", "metadata", "query"}
)

DEFAULT_CHARS_PER_TOKEN: float = 4.0
DEFAULT_MESSAGE_OVERHEAD_TOKENS: int = 4
DEFAULT_REPLY_PRIME_TOKENS: int = 3
DEFAULT_CACHE_MIN_PREFIX_TOKENS: int = 1024
DEFAULT_CACHE_BLOCK_TOKENS: int = 64

CLOSED_BOOK_BASELINE_ACCURACY: float = 0.561
ORACLE_SINGLE_DOC_ACCURACY: float = 0.883

_LEXICAL_PIECE_RE = re.compile(r"\s*\S+|\s+")
_WORD_RE = re.compile(r"[a-z0-9áéíóúüñ_]+")
_CLAUSE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_OPEN_TASK_RE = re.compile(
    r"\b(todo|pending|need to|remaining|follow[- ]?up|next step|open task|pendiente|por hacer|falta|migrar)\b",
    re.IGNORECASE,
)
_CONSTRAINT_RE = re.compile(
    r"(<=|>=|\$\s*\d|\busd\b|\b(budget|max|min|limit|must|never|cannot|cap|sla|latency|tope|límite|presupuesto|máximo|mínimo|no superar|restricción|constraint)\b)",
    re.IGNORECASE,
)
_DECISION_RE = re.compile(
    r"\b(decided|decision|chose|chosen|selected|approved|agreed|will use|we use|switched to|adopt|elegimos|decidimos|decisión|usaremos|aprobado|acordado|fijamos|descartamos)\b",
    re.IGNORECASE,
)
_FACT_RE = re.compile(
    r"\b(confirmed|found|version|port|region|región|status|endpoint|error|latency|iops)\b|[a-z_][a-z0-9_]*=",
    re.IGNORECASE,
)


class PromptEfficiencyError(Exception):
    """Excepción base para errores de compilación y optimización de contexto."""


class ContextBudgetError(PromptEfficiencyError):
    """Error lanzado cuando los componentes obligatorios exceden el presupuesto duro."""

    required_tokens: int
    available_tokens: int
    stage: str

    def __init__(
        self,
        message: str = "",
        *,
        required_tokens: int = 0,
        available_tokens: int = 0,
        stage: str = "",
    ) -> None:
        super().__init__(message)
        self.required_tokens = required_tokens
        self.available_tokens = available_tokens
        self.stage = stage


def _require_non_neg_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"`{name}` must be a non-negative integer, got {value!r}.")
    return value


def _require_pos_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"`{name}` must be a positive integer, got {value!r}.")
    return value


def _require_finite_float(value: float, name: str, *, min_value: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"`{name}` must be a finite number, got {value!r}.")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < min_value:
        raise ValueError(f"`{name}` must be >= {min_value} and finite, got {value!r}.")
    return numeric


def _require_unit_float(value: float, name: str) -> float:
    numeric = _require_finite_float(value, name, min_value=0.0)
    if numeric > 1.0:
        raise ValueError(f"`{name}` must be in [0.0, 1.0], got {value!r}.")
    return numeric


@dataclass(frozen=True, slots=True)
class ToolCall:
    """Invocación de herramienta emitida dentro de un turno `assistant`."""

    id: str
    name: str
    arguments: str = "{}"

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("`ToolCall.id` must be a non-empty string.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("`ToolCall.name` must be a non-empty string.")
        if not isinstance(self.arguments, str):
            raise ValueError("`ToolCall.arguments` must be a string.")

    def to_dict(self) -> dict[str, Any]:
        """Serializa el `ToolCall` a formato estándar de chat completions."""
        return {
            "id": self.id,
            "type": "function",
            "function": {"name": self.name, "arguments": self.arguments},
        }


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """Definición de herramienta disponible para el agente."""

    name: str
    description: str
    parameters: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("`ToolSpec.name` must be a non-empty string.")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("`ToolSpec.description` must be a non-empty string.")
        if not isinstance(self.parameters, dict):
            raise TypeError("`ToolSpec.parameters` must be a dict.")
        object.__setattr__(self, "parameters", copy.deepcopy(self.parameters))

    def to_canonical_dict(self) -> dict[str, Any]:
        """Retorna una copia profunda canónica de la definición de herramienta."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": copy.deepcopy(self.parameters),
        }


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Mensaje inmutable dentro de una conversación con soporte para `tool_calls`."""

    role: Role
    content: str
    name: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None

    def __post_init__(self) -> None:
        if self.role not in VALID_ROLES:
            raise ValueError(f"Invalid role {self.role!r}; expected one of {sorted(VALID_ROLES)}.")
        if not isinstance(self.content, str):
            raise ValueError("`content` must be a string.")
        if self.name is not None and (not isinstance(self.name, str) or not self.name.strip()):
            raise ValueError("`name` must be None or a non-empty string.")
        if not isinstance(self.tool_calls, tuple):
            object.__setattr__(self, "tool_calls", tuple(self.tool_calls))
        for tc in self.tool_calls:
            if not isinstance(tc, ToolCall):
                raise TypeError("All elements of `tool_calls` must be ToolCall instances.")
        if self.tool_calls and self.role != "assistant":
            raise ValueError("Only `assistant` messages may carry `tool_calls`.")
        if self.role == "tool":
            if not isinstance(self.tool_call_id, str) or not self.tool_call_id.strip():
                raise ValueError("`tool` messages must define a non-empty `tool_call_id`.")
        elif self.tool_call_id is not None:
            raise ValueError("`tool_call_id` is only valid on `role='tool'` messages.")

    def to_dict(self) -> dict[str, Any]:
        """Serializa el mensaje al formato estándar de APIs de chat."""
        payload: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.name is not None:
            payload["name"] = self.name
        if self.tool_calls:
            payload["tool_calls"] = [tc.to_dict() for tc in self.tool_calls]
        if self.tool_call_id is not None:
            payload["tool_call_id"] = self.tool_call_id
        return payload


@dataclass(frozen=True, slots=True)
class FewShotExample:
    """Ejemplo few-shot candidato para selección dinámica por consulta."""

    example_id: str
    user_input: str
    assistant_output: str
    tags: tuple[str, ...] = ()
    embedding_hint: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.example_id, str) or not self.example_id.strip():
            raise ValueError("`example_id` must be a non-empty string.")
        if not isinstance(self.user_input, str) or not self.user_input.strip():
            raise ValueError("`user_input` must be a non-empty string.")
        if not isinstance(self.assistant_output, str) or not self.assistant_output.strip():
            raise ValueError("`assistant_output` must be a non-empty string.")
        if not isinstance(self.tags, tuple):
            object.__setattr__(self, "tags", tuple(self.tags))
        if not isinstance(self.embedding_hint, tuple):
            object.__setattr__(self, "embedding_hint", tuple(float(x) for x in self.embedding_hint))
        for val in self.embedding_hint:
            if isinstance(val, bool) or not math.isfinite(float(val)):
                raise ValueError("All `embedding_hint` values must be finite numbers.")


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    """Fragmento de documento recuperado para RAG y posicionamiento anti-Lost-in-the-Middle."""

    chunk_id: str
    content: str
    relevance_score: float
    title: str = ""
    source: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.chunk_id, str) or not self.chunk_id.strip():
            raise ValueError("`chunk_id` must be a non-empty string.")
        if not isinstance(self.content, str):
            raise ValueError("`content` must be a string.")
        _require_finite_float(self.relevance_score, "relevance_score", min_value=-1e9)
        if not isinstance(self.title, str):
            raise ValueError("`title` must be a string.")
        if not isinstance(self.source, str):
            raise ValueError("`source` must be a string.")


@dataclass(frozen=True, slots=True)
class TurnMetadata:
    """Metadatos volátiles por turno que nunca deben invalidar el prefijo estático."""

    timestamp: str = ""
    user_id: str = ""
    request_id: str = ""
    extra: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        for field_name in ("timestamp", "user_id", "request_id"):
            if not isinstance(getattr(self, field_name), str):
                raise ValueError(f"`{field_name}` must be a string.")
        if not isinstance(self.extra, tuple):
            object.__setattr__(self, "extra", tuple(self.extra))
        for item in self.extra:
            if not isinstance(item, tuple) or len(item) != 2:
                raise ValueError("Each item in `extra` must be a (key, value) tuple.")
            k, v = item
            if not isinstance(k, str) or not isinstance(v, str) or not k.strip():
                raise ValueError("Each `extra` entry must be a (non-empty str, str) pair.")

    @property
    def is_empty(self) -> bool:
        """Indica si no hay ningún metadato volátil definido."""
        return not (
            self.timestamp.strip()
            or self.user_id.strip()
            or self.request_id.strip()
            or any(v.strip() for _, v in self.extra)
        )

    def render(self) -> str:
        """Serializa los metadatos de forma determinista para el sufijo del turno."""
        parts: list[str] = []
        if self.timestamp.strip():
            parts.append(f"timestamp={self.timestamp.strip()}")
        if self.user_id.strip():
            parts.append(f"user_id={self.user_id.strip()}")
        if self.request_id.strip():
            parts.append(f"request_id={self.request_id.strip()}")
        for key, value in sorted(self.extra, key=lambda kv: kv[0]):
            if value.strip():
                parts.append(f"{key.strip()}={value.strip()}")
        return " | ".join(parts)


@dataclass(frozen=True, slots=True)
class CompactedMemory:
    """Memoria estructurada que sobrevive a la compactación de turnos antiguos."""

    decisions: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    facts: tuple[str, ...] = ()
    open_tasks: tuple[str, ...] = ()
    compacted_turns: int = 0

    def __post_init__(self) -> None:
        _require_non_neg_int(self.compacted_turns, "compacted_turns")
        for attr in ("decisions", "constraints", "facts", "open_tasks"):
            val = getattr(self, attr)
            if not isinstance(val, tuple):
                object.__setattr__(self, attr, tuple(val))
            for entry in getattr(self, attr):
                if not isinstance(entry, str):
                    raise ValueError(f"All items in `{attr}` must be strings.")

    @property
    def is_empty(self) -> bool:
        """Indica si la memoria estructurada no contiene entradas registradas."""
        return not (self.decisions or self.constraints or self.facts or self.open_tasks)

    def render(self) -> str:
        """Formatea la memoria estructurada de manera compacta y determinista."""
        if self.is_empty:
            return ""
        sections: list[str] = [f"[COMPACTED CONVERSATION MEMORY | turns={self.compacted_turns}]"]
        for title, items in (
            ("Decisions", self.decisions),
            ("Constraints", self.constraints),
            ("Facts", self.facts),
            ("Open Tasks", self.open_tasks),
        ):
            if items:
                sections.append(f"{title}:")
                sections.extend(f"- {item}" for item in items)
        return "\n".join(sections)


@dataclass(frozen=True, slots=True)
class PromptSegment:
    """Segmento lógico auditado dentro del prompt compilado."""

    name: str
    kind: SegmentKind
    content: str
    token_count: int
    cacheable: bool = True
    position_index: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("`PromptSegment.name` must be a non-empty string.")
        if self.kind not in VALID_SEGMENT_KINDS:
            raise ValueError(
                f"Invalid segment kind {self.kind!r}; expected one of {sorted(VALID_SEGMENT_KINDS)}."
            )
        if not isinstance(self.content, str):
            raise ValueError("`PromptSegment.content` must be a string.")
        _require_non_neg_int(self.token_count, "token_count")
        _require_non_neg_int(self.position_index, "position_index")


@dataclass(frozen=True, slots=True)
class PromptCacheStats:
    """Métricas de KV/Prompt Cache para un turno individual o secuencia acumulada."""

    total_input_tokens: int
    cached_prefix_tokens: int
    uncached_input_tokens: int
    cache_hit_rate: float
    turns_evaluated: int = 1
    cache_hits: int = 0
    estimated_cost_savings_ratio: float = 0.0

    def __post_init__(self) -> None:
        _require_non_neg_int(self.total_input_tokens, "total_input_tokens")
        _require_non_neg_int(self.cached_prefix_tokens, "cached_prefix_tokens")
        _require_non_neg_int(self.uncached_input_tokens, "uncached_input_tokens")
        _require_non_neg_int(self.turns_evaluated, "turns_evaluated")
        _require_non_neg_int(self.cache_hits, "cache_hits")
        _require_unit_float(self.cache_hit_rate, "cache_hit_rate")
        _require_unit_float(self.estimated_cost_savings_ratio, "estimated_cost_savings_ratio")
        if self.cached_prefix_tokens > self.total_input_tokens:
            raise ValueError("`cached_prefix_tokens` cannot exceed `total_input_tokens`.")
        if self.cached_prefix_tokens + self.uncached_input_tokens != self.total_input_tokens:
            raise ValueError(
                "`cached_prefix_tokens + uncached_input_tokens` must equal `total_input_tokens`."
            )


@dataclass(frozen=True, slots=True)
class CompactionResult:
    """Resultado de compactar un historial respetando sistema, cola reciente y pares tool."""

    messages: tuple[ChatMessage, ...]
    memory: CompactedMemory
    evicted_groups: int
    kept_groups: int
    total_tokens: int


@dataclass(frozen=True, slots=True)
class PromptBuildResult:
    """Resultado final compilado y auditado bajo presupuesto duro de contexto."""

    messages: tuple[ChatMessage, ...]
    segments: tuple[PromptSegment, ...]
    total_input_tokens: int
    max_output_tokens: int
    max_context_tokens: int
    available_input_budget: int
    selected_few_shot_ids: tuple[str, ...] = ()
    selected_chunk_ids: tuple[str, ...] = ()
    compacted_memory: CompactedMemory | None = None
    trimmed_message_count: int = 0
    cache_stats: PromptCacheStats | None = None

    @property
    def total_window_tokens(self) -> int:
        """Consumo total de ventana (`total_input_tokens + max_output_tokens`)."""
        return self.total_input_tokens + self.max_output_tokens

    @property
    def budget_utilization(self) -> float:
        """Fracción utilizada del presupuesto neto de entrada (`[0.0, 1.0]`)."""
        if self.available_input_budget <= 0:
            return 0.0
        return self.total_input_tokens / float(self.available_input_budget)


def format_few_shot_example(example: FewShotExample) -> str:
    """Formatea un `FewShotExample` de forma canónica para conteo y render."""
    return f"User: {example.user_input}\nAssistant: {example.assistant_output}"


def format_document_chunk(chunk: DocumentChunk) -> str:
    """Formatea un `DocumentChunk` con su identificador y título opcional."""
    if chunk.title.strip():
        return f"[{chunk.chunk_id}] (Title: {chunk.title.strip()}) {chunk.content}"
    return f"[{chunk.chunk_id}] {chunk.content}"


# ---------------------------------------------------------------------------
# Etapa 1: Token Estimator & KV Prefix Cache Simulator
# ---------------------------------------------------------------------------


def _iter_text_tokens(text: str, *, chars_per_token: float) -> Iterator[str]:
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a string, got {type(text).__name__}.")
    cpt = _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)
    if not text:
        return
    for piece in _LEXICAL_PIECE_RE.findall(text):
        raw = piece.encode("utf-8")
        n_sub = max(1, math.ceil(len(raw) / cpt))
        for idx in range(n_sub):
            start = min(len(raw), round(idx * cpt))
            end = (
                len(raw)
                if idx == n_sub - 1
                else min(len(raw), max(start, round((idx + 1) * cpt)))
            )
            yield f"t:{idx}:{raw[start:end].hex()}"


def estimate_tokens(text: str, *, chars_per_token: float = DEFAULT_CHARS_PER_TOKEN) -> int:
    """Estima el número de tokens de `text` de forma determinista y segura para presupuestos."""
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a string, got {type(text).__name__}.")
    cpt = _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)
    if not text:
        return 0
    total = 0
    for piece in _LEXICAL_PIECE_RE.findall(text):
        total += max(1, math.ceil(len(piece.encode("utf-8")) / cpt))
    return total


def estimate_message_tokens(
    message: ChatMessage,
    *,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> int:
    """Calcula los tokens de un `ChatMessage` incluyendo overhead de framing y `tool_calls`."""
    if not isinstance(message, ChatMessage):
        raise TypeError(f"Expected ChatMessage, got {type(message).__name__}.")
    ov = _require_non_neg_int(overhead_tokens, "overhead_tokens")
    cpt = _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)

    total = ov + estimate_tokens(message.role, chars_per_token=cpt)
    total += estimate_tokens(message.content, chars_per_token=cpt)
    if message.name is not None:
        total += estimate_tokens(message.name, chars_per_token=cpt)
    if message.tool_call_id is not None:
        total += estimate_tokens(message.tool_call_id, chars_per_token=cpt)
    for tc in message.tool_calls:
        total += 4
        total += estimate_tokens(tc.id, chars_per_token=cpt)
        total += estimate_tokens(tc.name, chars_per_token=cpt)
        total += estimate_tokens(tc.arguments, chars_per_token=cpt)
    return total


def estimate_messages_tokens(
    messages: Sequence[ChatMessage],
    *,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> int:
    """Calcula el total de tokens de una secuencia de mensajes (`0` si está vacía)."""
    _require_non_neg_int(overhead_tokens, "overhead_tokens")
    _require_non_neg_int(reply_prime_tokens, "reply_prime_tokens")
    _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)
    if not messages:
        return 0
    return (
        sum(
            estimate_message_tokens(
                msg, overhead_tokens=overhead_tokens, chars_per_token=chars_per_token
            )
            for msg in messages
        )
        + reply_prime_tokens
    )


def tokenize_for_cache(
    messages: Sequence[ChatMessage],
    *,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> tuple[str, ...]:
    """Convierte `messages` en una secuencia determinista de tokens para simular KV-Cache."""
    ov = _require_non_neg_int(overhead_tokens, "overhead_tokens")
    rp = _require_non_neg_int(reply_prime_tokens, "reply_prime_tokens")
    cpt = _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)
    if not messages:
        return ()

    tokens: list[str] = []
    for msg in messages:
        if not isinstance(msg, ChatMessage):
            raise TypeError(f"Expected ChatMessage, got {type(msg).__name__}.")
        tokens.extend(f"ov:{i}:{msg.role}" for i in range(ov))
        tokens.extend(_iter_text_tokens(msg.role, chars_per_token=cpt))
        tokens.extend(_iter_text_tokens(msg.content, chars_per_token=cpt))
        if msg.name is not None:
            tokens.extend(_iter_text_tokens(msg.name, chars_per_token=cpt))
        if msg.tool_call_id is not None:
            tokens.extend(_iter_text_tokens(msg.tool_call_id, chars_per_token=cpt))
        for tc in msg.tool_calls:
            tokens.extend(f"tc:{i}" for i in range(4))
            tokens.extend(_iter_text_tokens(tc.id, chars_per_token=cpt))
            tokens.extend(_iter_text_tokens(tc.name, chars_per_token=cpt))
            tokens.extend(_iter_text_tokens(tc.arguments, chars_per_token=cpt))

    tokens.extend(f"prime:{i}" for i in range(rp))
    return tuple(tokens)


class PrefixCacheSimulator:
    """Simulador determinista de KV/Prompt Cache basado en coincidencia exacta de prefijo."""

    def __init__(
        self,
        *,
        min_cacheable_tokens: int = DEFAULT_CACHE_MIN_PREFIX_TOKENS,
        block_size_tokens: int = DEFAULT_CACHE_BLOCK_TOKENS,
        max_cached_prefixes: int = 128,
        cached_discount: float = 0.75,
        overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
        reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
        chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
    ) -> None:
        _require_pos_int(min_cacheable_tokens, "min_cacheable_tokens")
        _require_pos_int(block_size_tokens, "block_size_tokens")
        _require_pos_int(max_cached_prefixes, "max_cached_prefixes")
        _require_unit_float(cached_discount, "cached_discount")
        _require_non_neg_int(overhead_tokens, "overhead_tokens")
        _require_non_neg_int(reply_prime_tokens, "reply_prime_tokens")
        _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)

        self._min_cacheable_tokens = min_cacheable_tokens
        self._block_size_tokens = block_size_tokens
        self._max_cached_prefixes = max_cached_prefixes
        self._cached_discount = float(cached_discount)
        self._overhead_tokens = overhead_tokens
        self._reply_prime_tokens = reply_prime_tokens
        self._chars_per_token = float(chars_per_token)
        self._cached_entries: list[tuple[str, ...]] = []
        self._total_tokens = 0
        self._cached_tokens = 0
        self._turns = 0
        self._hits = 0

    def _build_stats(
        self, total: int, cached: int, turns: int, hits: int
    ) -> PromptCacheStats:
        hit_rate = (cached / float(total)) if total > 0 else 0.0
        savings = hit_rate * self._cached_discount
        return PromptCacheStats(
            total_input_tokens=total,
            cached_prefix_tokens=cached,
            uncached_input_tokens=total - cached,
            cache_hit_rate=hit_rate,
            turns_evaluated=turns,
            cache_hits=hits,
            estimated_cost_savings_ratio=savings,
        )

    @property
    def stats(self) -> PromptCacheStats:
        """Retorna las estadísticas acumuladas de caché desde el inicio o último `reset()`."""
        return self._build_stats(
            self._total_tokens, self._cached_tokens, self._turns, self._hits
        )

    def reset(self) -> None:
        """Reinicia la caché almacenada y los contadores acumulados."""
        self._cached_entries.clear()
        self._total_tokens = 0
        self._cached_tokens = 0
        self._turns = 0
        self._hits = 0

    def evaluate_turn(self, messages: Sequence[ChatMessage]) -> PromptCacheStats:
        """Evalúa un turno contra la caché actual, actualiza LRU y retorna sus métricas."""
        seq = tokenize_for_cache(
            messages,
            overhead_tokens=self._overhead_tokens,
            reply_prime_tokens=self._reply_prime_tokens,
            chars_per_token=self._chars_per_token,
        )
        total = len(seq)

        best_lcp = 0
        best_idx = -1
        for idx, cached_seq in enumerate(self._cached_entries):
            limit = min(total, len(cached_seq))
            common = 0
            while common < limit and seq[common] == cached_seq[common]:
                common += 1
            if common > best_lcp:
                best_lcp = common
                best_idx = idx

        cached = 0
        if best_lcp >= self._min_cacheable_tokens:
            cached = (best_lcp // self._block_size_tokens) * self._block_size_tokens

        if best_idx != -1 and seq == self._cached_entries[best_idx]:
            matched_entry = self._cached_entries.pop(best_idx)
            self._cached_entries.append(matched_entry)
        else:
            if len(self._cached_entries) >= self._max_cached_prefixes:
                self._cached_entries.pop(0)
            self._cached_entries.append(seq)

        is_hit = 1 if cached > 0 else 0
        self._total_tokens += total
        self._cached_tokens += cached
        self._turns += 1
        self._hits += is_hit
        return self._build_stats(total, cached, 1, is_hit)

    def evaluate_sequence(
        self, turns: Sequence[Sequence[ChatMessage]]
    ) -> PromptCacheStats:
        """Evalúa secuencialmente una serie de turnos y retorna métricas acumuladas."""
        seq_total = 0
        seq_cached = 0
        seq_turns = 0
        seq_hits = 0
        for turn_messages in turns:
            turn_stat = self.evaluate_turn(turn_messages)
            seq_total += turn_stat.total_input_tokens
            seq_cached += turn_stat.cached_prefix_tokens
            seq_turns += 1
            seq_hits += turn_stat.cache_hits
        return self._build_stats(seq_total, seq_cached, seq_turns, seq_hits)


# ---------------------------------------------------------------------------
# Etapa 2: History Trimming & Compaction (System + Atomic Tool Pairs + Decisions)
# ---------------------------------------------------------------------------


def group_atomic_history(
    messages: Sequence[ChatMessage],
) -> tuple[tuple[ChatMessage, ...], list[tuple[ChatMessage, ...]]]:
    """Separa los mensajes `system` iniciales y agrupa bloques atómicos de conversación."""
    pinned_system: list[ChatMessage] = []
    idx = 0
    n = len(messages)
    while idx < n:
        msg = messages[idx]
        if not isinstance(msg, ChatMessage):
            raise TypeError(f"Expected ChatMessage, got {type(msg).__name__}.")
        if msg.role == "system":
            pinned_system.append(msg)
            idx += 1
        else:
            break

    groups: list[tuple[ChatMessage, ...]] = []
    while idx < n:
        msg = messages[idx]
        if not isinstance(msg, ChatMessage):
            raise TypeError(f"Expected ChatMessage, got {type(msg).__name__}.")
        if msg.role == "tool":
            raise ValueError(
                f"Orphan `tool` message (tool_call_id={msg.tool_call_id!r}) without preceding assistant tool_calls."
            )
        if msg.role == "assistant" and msg.tool_calls:
            expected_ids = {tc.id for tc in msg.tool_calls}
            seen_ids: set[str] = set()
            block: list[ChatMessage] = [msg]
            idx += 1
            while idx < n and messages[idx].role == "tool":
                tool_msg = messages[idx]
                if not isinstance(tool_msg, ChatMessage):
                    raise TypeError(f"Expected ChatMessage, got {type(tool_msg).__name__}.")
                tc_id = tool_msg.tool_call_id or ""
                if tc_id not in expected_ids:
                    raise ValueError(
                        f"Unexpected `tool` response tool_call_id={tc_id!r}; expected one of {sorted(expected_ids)}."
                    )
                if tc_id in seen_ids:
                    raise ValueError(f"Duplicate `tool` response for tool_call_id={tc_id!r}.")
                seen_ids.add(tc_id)
                block.append(tool_msg)
                idx += 1
            if seen_ids != expected_ids:
                missing = sorted(expected_ids - seen_ids)
                raise ValueError(f"Incomplete tool_calls group; missing tool responses for {missing}.")
            groups.append(tuple(block))
        else:
            groups.append((msg,))
            idx += 1

    return tuple(pinned_system), groups


def trim_history_to_budget(
    messages: Sequence[ChatMessage],
    *,
    token_budget: int,
    keep_last_group: bool = True,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> tuple[ChatMessage, ...]:
    """Recorta los grupos atómicos más antiguos manteniendo intactos `system` y bloques tool."""
    _require_non_neg_int(token_budget, "token_budget")
    pinned_system, groups = group_atomic_history(messages)
    if not pinned_system and not groups:
        return ()

    min_suffix = groups[-1] if (keep_last_group and groups) else ()
    mandatory = (*pinned_system, *min_suffix)
    mandatory_tokens = estimate_messages_tokens(
        mandatory,
        overhead_tokens=overhead_tokens,
        reply_prime_tokens=reply_prime_tokens,
        chars_per_token=chars_per_token,
    )
    if mandatory_tokens > token_budget:
        raise ContextBudgetError(
            f"Mandatory history ({mandatory_tokens} tokens) exceeds budget ({token_budget} tokens).",
            required_tokens=mandatory_tokens,
            available_tokens=token_budget,
            stage="trim_history",
        )

    start_idx = 0
    while start_idx <= len(groups):
        if keep_last_group and groups and start_idx >= len(groups):
            break
        candidate = (*pinned_system, *(m for grp in groups[start_idx:] for m in grp))
        used = estimate_messages_tokens(
            candidate,
            overhead_tokens=overhead_tokens,
            reply_prime_tokens=reply_prime_tokens,
            chars_per_token=chars_per_token,
        )
        if used <= token_budget:
            return candidate
        start_idx += 1

    return pinned_system


def _append_unique(target: list[str], seen: set[str], text: str) -> None:
    cleaned = " ".join(text.strip().split())
    if len(cleaned) < 3:
        return
    key = cleaned.lower()
    if key not in seen:
        seen.add(key)
        target.append(cleaned)


def _summarize_tool_message(msg: ChatMessage) -> str:
    prefix = f"{msg.name}: " if msg.name else "tool: "
    raw = msg.content.strip()
    if not raw:
        return ""
    if raw.startswith("{") and raw.endswith("}"):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            pairs = [f"{k}={v}" for k, v in list(parsed.items())[:5]]
            if pairs:
                return prefix + ", ".join(pairs)
    first_line = raw.splitlines()[0].strip()
    return prefix + first_line[:160]


def _trim_memory_to_tokens(
    memory: CompactedMemory,
    max_tokens: int,
    *,
    chars_per_token: float,
) -> CompactedMemory:
    if memory.is_empty:
        return memory
    if max_tokens <= 0:
        return CompactedMemory(compacted_turns=memory.compacted_turns)

    decisions = list(memory.decisions)
    constraints = list(memory.constraints)
    facts = list(memory.facts)
    open_tasks = list(memory.open_tasks)

    def _current() -> CompactedMemory:
        return CompactedMemory(
            decisions=tuple(decisions),
            constraints=tuple(constraints),
            facts=tuple(facts),
            open_tasks=tuple(open_tasks),
            compacted_turns=memory.compacted_turns,
        )

    for bucket in (facts, open_tasks, constraints, decisions):
        while bucket and estimate_tokens(_current().render(), chars_per_token=chars_per_token) > max_tokens:
            bucket.pop()

    cur = _current()
    if estimate_tokens(cur.render(), chars_per_token=chars_per_token) > max_tokens:
        return CompactedMemory(compacted_turns=memory.compacted_turns)
    return cur


def extract_structured_memory(
    messages: Sequence[ChatMessage],
    *,
    existing_memory: CompactedMemory | None = None,
    max_tokens: int | None = None,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> CompactedMemory:
    """Extrae determinísticamente decisiones, restricciones, hechos y tareas pendientes."""
    if max_tokens is not None:
        _require_non_neg_int(max_tokens, "max_tokens")
    cpt = _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)

    decisions: list[str] = []
    constraints: list[str] = []
    facts: list[str] = []
    open_tasks: list[str] = []

    seen_decisions: set[str] = set()
    seen_constraints: set[str] = set()
    seen_facts: set[str] = set()
    seen_tasks: set[str] = set()

    if existing_memory is not None:
        for item in existing_memory.decisions:
            _append_unique(decisions, seen_decisions, item)
        for item in existing_memory.constraints:
            _append_unique(constraints, seen_constraints, item)
        for item in existing_memory.facts:
            _append_unique(facts, seen_facts, item)
        for item in existing_memory.open_tasks:
            _append_unique(open_tasks, seen_tasks, item)

    new_turn_count = 0
    for msg in messages:
        if not isinstance(msg, ChatMessage):
            raise TypeError(f"Expected ChatMessage, got {type(msg).__name__}.")
        if msg.role == "system":
            continue
        if msg.role == "user":
            new_turn_count += 1
        elif msg.role == "tool":
            summary = _summarize_tool_message(msg)
            if summary:
                _append_unique(facts, seen_facts, summary)
            continue

        if not msg.content.strip():
            continue

        for raw_clause in _CLAUSE_SPLIT_RE.split(msg.content.strip()):
            clause = " ".join(raw_clause.strip().split())
            if len(clause) < 3:
                continue
            lower = clause.lower()
            matched = False
            if lower.startswith(("todo:", "open task:", "pending:", "pendiente:")):
                _append_unique(open_tasks, seen_tasks, clause)
                matched = True
            elif lower.startswith(("constraint:", "limit:", "restricción:")):
                _append_unique(constraints, seen_constraints, clause)
                matched = True
            elif lower.startswith(("decision:", "decided:", "decisión:")):
                _append_unique(decisions, seen_decisions, clause)
                matched = True
            elif lower.startswith(("fact:", "hecho:")):
                _append_unique(facts, seen_facts, clause)
                matched = True

            if not matched:
                if _OPEN_TASK_RE.search(clause):
                    _append_unique(open_tasks, seen_tasks, clause)
                    matched = True
                if _CONSTRAINT_RE.search(clause):
                    _append_unique(constraints, seen_constraints, clause)
                    matched = True
                if _DECISION_RE.search(clause):
                    _append_unique(decisions, seen_decisions, clause)
                    matched = True
                if not matched and _FACT_RE.search(clause):
                    _append_unique(facts, seen_facts, clause)

    if new_turn_count == 0 and messages:
        new_turn_count = 1
    total_turns = (existing_memory.compacted_turns if existing_memory else 0) + new_turn_count

    memory = CompactedMemory(
        decisions=tuple(decisions),
        constraints=tuple(constraints),
        facts=tuple(facts),
        open_tasks=tuple(open_tasks),
        compacted_turns=total_turns,
    )
    if max_tokens is not None:
        memory = _trim_memory_to_tokens(memory, max_tokens, chars_per_token=cpt)
    return memory


def compact_history(
    messages: Sequence[ChatMessage],
    *,
    token_budget: int,
    recent_groups_to_keep: int = 2,
    existing_memory: CompactedMemory | None = None,
    summarizer: Callable[[Sequence[ChatMessage], CompactedMemory | None], CompactedMemory]
    | None = None,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> CompactionResult:
    """Compacta grupos antiguos en `CompactedMemory` preservando `system` y cola reciente."""
    _require_non_neg_int(token_budget, "token_budget")
    _require_non_neg_int(recent_groups_to_keep, "recent_groups_to_keep")
    ov = _require_non_neg_int(overhead_tokens, "overhead_tokens")
    rp = _require_non_neg_int(reply_prime_tokens, "reply_prime_tokens")
    cpt = _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)

    pinned_system, groups = group_atomic_history(messages)
    if not pinned_system and not groups:
        base_mem = existing_memory if existing_memory is not None else CompactedMemory()
        return CompactionResult(
            messages=(),
            memory=base_mem,
            evicted_groups=0,
            kept_groups=0,
            total_tokens=0,
        )

    keep_count = min(recent_groups_to_keep, len(groups))
    split_idx = len(groups) - keep_count
    evicted_groups = groups[:split_idx]
    kept_groups = groups[split_idx:]

    def _summarize(evicted_list: list[tuple[ChatMessage, ...]]) -> CompactedMemory:
        flat_evicted = [m for g in evicted_list for m in g]
        if not flat_evicted:
            return existing_memory if existing_memory is not None else CompactedMemory()
        if summarizer is not None:
            return summarizer(tuple(flat_evicted), existing_memory)
        return extract_structured_memory(
            flat_evicted, existing_memory=existing_memory, chars_per_token=cpt
        )

    def _assemble(
        mem: CompactedMemory, kept: list[tuple[ChatMessage, ...]]
    ) -> tuple[tuple[ChatMessage, ...], int]:
        rendered_mem = mem.render()
        mem_msgs = (ChatMessage(role="system", content=rendered_mem),) if rendered_mem else ()
        kept_msgs = tuple(m for grp in kept for m in grp)
        all_msgs = (*pinned_system, *mem_msgs, *kept_msgs)
        used = estimate_messages_tokens(
            all_msgs, overhead_tokens=ov, reply_prime_tokens=rp, chars_per_token=cpt
        )
        return all_msgs, used

    memory = _summarize(evicted_groups)
    assembled, total_tokens = _assemble(memory, kept_groups)

    while total_tokens > token_budget and len(kept_groups) > 1:
        moved_group = kept_groups.pop(0)
        evicted_groups.append(moved_group)
        memory = _summarize(evicted_groups)
        assembled, total_tokens = _assemble(memory, kept_groups)

    if total_tokens > token_budget and not memory.is_empty:
        kept_msgs = tuple(m for grp in kept_groups for m in grp)
        non_mem_msgs = (*pinned_system, *kept_msgs)
        non_mem_tokens = estimate_messages_tokens(
            non_mem_msgs, overhead_tokens=ov, reply_prime_tokens=rp, chars_per_token=cpt
        )
        extra_prime = rp if not non_mem_msgs else 0
        mem_fixed = ov + estimate_tokens("system", chars_per_token=cpt) + extra_prime
        max_mem_content_tokens = max(0, token_budget - non_mem_tokens - mem_fixed)
        memory = _trim_memory_to_tokens(memory, max_mem_content_tokens, chars_per_token=cpt)
        assembled, total_tokens = _assemble(memory, kept_groups)

    if total_tokens > token_budget and len(kept_groups) == 1 and recent_groups_to_keep == 0:
        moved_group = kept_groups.pop(0)
        evicted_groups.append(moved_group)
        memory = _summarize(evicted_groups)
        assembled, total_tokens = _assemble(memory, kept_groups)

    if total_tokens > token_budget:
        raise ContextBudgetError(
            f"Compacted history ({total_tokens} tokens) still exceeds budget ({token_budget} tokens).",
            required_tokens=total_tokens,
            available_tokens=token_budget,
            stage="compact_history",
        )

    return CompactionResult(
        messages=assembled,
        memory=memory,
        evicted_groups=len(evicted_groups),
        kept_groups=len(kept_groups),
        total_tokens=total_tokens,
    )


# ---------------------------------------------------------------------------
# Etapa 3: Dynamic Few-Shot & Lost-in-the-Middle Edge Positioning
# ---------------------------------------------------------------------------


def _cosine_vectors(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    if len(vec_a) != len(vec_b):
        raise ValueError(
            f"Embedding vector length mismatch: {len(vec_a)} != {len(vec_b)}."
        )
    if not vec_a:
        return 0.0
    dot = sum(float(a) * float(b) for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(float(a) * float(a) for a in vec_a))
    norm_b = math.sqrt(sum(float(b) * float(b) for b in vec_b))
    if norm_a <= 0.0 or norm_b <= 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def compute_text_similarity(
    query: str,
    text: str,
    *,
    tags: Sequence[str] = (),
) -> float:
    """Calcula similitud coseno léxica determinista en `[0.0, 1.0]` entre `query` y `text + tags`."""
    if not isinstance(query, str) or not isinstance(text, str):
        raise TypeError("`query` and `text` must be strings.")
    q_counts = Counter(_WORD_RE.findall(query.lower()))
    target_str = f"{text} {' '.join(tags)}".lower()
    t_counts = Counter(_WORD_RE.findall(target_str))
    if not q_counts or not t_counts:
        return 0.0
    dot = sum(q_counts[tok] * t_counts[tok] for tok in q_counts if tok in t_counts)
    if dot <= 0:
        return 0.0
    norm_q = math.sqrt(sum(v * v for v in q_counts.values()))
    norm_t = math.sqrt(sum(v * v for v in t_counts.values()))
    return max(0.0, min(1.0, dot / (norm_q * norm_t)))


def select_dynamic_few_shot(
    query: str,
    candidates: Sequence[FewShotExample],
    *,
    token_budget: int,
    max_examples: int = 3,
    min_similarity: float = 0.0,
    query_embedding: Sequence[float] | None = None,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> tuple[FewShotExample, ...]:
    """Selecciona dinámicamente los ejemplos `few-shot` más relevantes dentro de `token_budget`."""
    if not isinstance(query, str):
        raise TypeError("`query` must be a string.")
    _require_non_neg_int(token_budget, "token_budget")
    _require_non_neg_int(max_examples, "max_examples")
    min_sim = _require_unit_float(min_similarity, "min_similarity")
    cpt = _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)

    if not query.strip() or token_budget == 0 or max_examples == 0 or not candidates:
        return ()

    scored: list[tuple[float, int, FewShotExample]] = []
    for idx, ex in enumerate(candidates):
        if not isinstance(ex, FewShotExample):
            raise TypeError(f"Expected FewShotExample, got {type(ex).__name__}.")
        if query_embedding is not None and ex.embedding_hint:
            score = _cosine_vectors(query_embedding, ex.embedding_hint)
        else:
            score = compute_text_similarity(query, ex.user_input, tags=ex.tags)
        if score >= min_sim:
            scored.append((score, idx, ex))

    scored.sort(key=lambda item: (-item[0], item[1]))

    seen_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    selected: list[FewShotExample] = []
    rendered_parts: list[str] = []

    for _, _, ex in scored:
        ex_id_key = ex.example_id.strip()
        pair_key = (ex.user_input.strip().lower(), ex.assistant_output.strip().lower())
        if ex_id_key in seen_ids or pair_key in seen_pairs:
            continue

        candidate_str = format_few_shot_example(ex)
        candidate_block = "\n\n".join([*rendered_parts, candidate_str])
        if estimate_tokens(candidate_block, chars_per_token=cpt) <= token_budget:
            seen_ids.add(ex_id_key)
            seen_pairs.add(pair_key)
            selected.append(ex)
            rendered_parts.append(candidate_str)
            if len(selected) >= max_examples:
                break

    return tuple(selected)


def position_chunks_lost_in_middle(
    chunks: Sequence[DocumentChunk],
    *,
    top_k: int | None = None,
    token_budget: int | None = None,
    min_relevance: float = 0.0,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> tuple[DocumentChunk, ...]:
    """Filtra, trunca (`top_k` / `token_budget`) y reordena chunks hacia los extremos `[1, 3, ..., 4, 2]`."""
    if top_k is not None:
        _require_non_neg_int(top_k, "top_k")
    if token_budget is not None:
        _require_non_neg_int(token_budget, "token_budget")
    min_rel = _require_finite_float(min_relevance, "min_relevance", min_value=-1e9)
    cpt = _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)

    if not chunks or top_k == 0 or token_budget == 0:
        return ()

    best_by_id: dict[str, tuple[float, int, DocumentChunk]] = {}
    for idx, chunk in enumerate(chunks):
        if not isinstance(chunk, DocumentChunk):
            raise TypeError(f"Expected DocumentChunk, got {type(chunk).__name__}.")
        if chunk.relevance_score < min_rel:
            continue
        cid = chunk.chunk_id.strip()
        existing = best_by_id.get(cid)
        if existing is None or chunk.relevance_score > existing[0]:
            best_by_id[cid] = (chunk.relevance_score, idx, chunk)

    ranked = [
        item[2]
        for item in sorted(best_by_id.values(), key=lambda entry: (-entry[0], entry[1]))
    ]
    if top_k is not None:
        ranked = ranked[:top_k]

    if token_budget is not None:
        kept: list[DocumentChunk] = []
        rendered_parts: list[str] = []
        for chunk in ranked:
            chunk_str = format_document_chunk(chunk)
            candidate_block = "\n".join([*rendered_parts, chunk_str])
            if estimate_tokens(candidate_block, chars_per_token=cpt) <= token_budget:
                kept.append(chunk)
                rendered_parts.append(chunk_str)
    else:
        kept = ranked

    if len(kept) <= 2:
        return tuple(kept)

    evens = [kept[i] for i in range(0, len(kept), 2)]
    odds = [kept[i] for i in range(1, len(kept), 2)]
    return tuple([*evens, *reversed(odds)])


def estimate_u_curve_accuracy(
    ordered_chunks: Sequence[DocumentChunk],
    *,
    gold_chunk_id: str,
) -> float:
    """Estima la exactitud esperada según la curva empírica U de Liu et al. (2023)."""
    if not isinstance(gold_chunk_id, str) or not gold_chunk_id.strip():
        raise ValueError("`gold_chunk_id` must be a non-empty string.")
    n = len(ordered_chunks)
    gold_idx = -1
    for idx, chunk in enumerate(ordered_chunks):
        if chunk.chunk_id == gold_chunk_id:
            gold_idx = idx
            break
    if gold_idx == -1:
        return CLOSED_BOOK_BASELINE_ACCURACY
    if n == 1:
        return ORACLE_SINGLE_DOC_ACCURACY
    p = gold_idx / float(n - 1)
    score = 0.628 * (p * p) - 0.754 * p + 0.758
    return max(0.0, min(1.0, score))


# ---------------------------------------------------------------------------
# Etapa 4: End-to-End PromptOptimizer / PromptCompiler
# ---------------------------------------------------------------------------


def canonicalize_tools(tools: Sequence[ToolSpec]) -> str:
    """Serializa herramientas ordenadas determinísticamente para preservar el KV-Cache."""
    if not tools:
        return ""
    sorted_tools = sorted(tools, key=lambda t: (t.name, t.description))
    payload = [t.to_canonical_dict() for t in sorted_tools]
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class PromptOptimizer:
    """Compilador end-to-end de prompts bajo presupuesto duro, anti-Lost-in-the-Middle y KV-Cache."""

    def __init__(
        self,
        *,
        max_context_tokens: int = 8192,
        max_output_tokens: int = 1024,
        system_prompt: str = "",
        tools: Sequence[ToolSpec] = (),
        base_few_shot: Sequence[FewShotExample] = (),
        few_shot_pool: Sequence[FewShotExample] = (),
        chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
        overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
        reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
        few_shot_budget_ratio: float = 0.15,
        docs_budget_ratio: float = 0.35,
        max_few_shot: int = 3,
        min_few_shot_similarity: float = 0.15,
        top_k_docs: int = 8,
        min_doc_relevance: float = 0.0,
        recent_history_groups: int = 4,
        cache_simulator: PrefixCacheSimulator | None = None,
    ) -> None:
        _require_pos_int(max_context_tokens, "max_context_tokens")
        _require_pos_int(max_output_tokens, "max_output_tokens")
        if not isinstance(system_prompt, str):
            raise ValueError("`system_prompt` must be a string.")
        _require_finite_float(chars_per_token, "chars_per_token", min_value=1e-6)
        _require_non_neg_int(overhead_tokens, "overhead_tokens")
        _require_non_neg_int(reply_prime_tokens, "reply_prime_tokens")
        _require_unit_float(few_shot_budget_ratio, "few_shot_budget_ratio")
        _require_unit_float(docs_budget_ratio, "docs_budget_ratio")
        if few_shot_budget_ratio + docs_budget_ratio > 1.0 + 1e-9:
            raise ValueError("`few_shot_budget_ratio + docs_budget_ratio` cannot exceed 1.0.")
        _require_non_neg_int(max_few_shot, "max_few_shot")
        _require_unit_float(min_few_shot_similarity, "min_few_shot_similarity")
        _require_non_neg_int(top_k_docs, "top_k_docs")
        _require_finite_float(min_doc_relevance, "min_doc_relevance", min_value=-1e9)
        _require_non_neg_int(recent_history_groups, "recent_history_groups")

        self._max_context_tokens = max_context_tokens
        self._max_output_tokens = max_output_tokens
        self._system_prompt = system_prompt
        self._tools = tuple(tools)
        self._base_few_shot = tuple(base_few_shot)
        self._few_shot_pool = tuple(few_shot_pool)
        self._chars_per_token = float(chars_per_token)
        self._overhead_tokens = overhead_tokens
        self._reply_prime_tokens = reply_prime_tokens
        self._few_shot_budget_ratio = float(few_shot_budget_ratio)
        self._docs_budget_ratio = float(docs_budget_ratio)
        self._max_few_shot = max_few_shot
        self._min_few_shot_similarity = float(min_few_shot_similarity)
        self._top_k_docs = top_k_docs
        self._min_doc_relevance = float(min_doc_relevance)
        self._recent_history_groups = recent_history_groups
        self._cache_simulator = cache_simulator

    @property
    def cache_stats(self) -> PromptCacheStats | None:
        """Retorna las estadísticas acumuladas del `cache_simulator` asociado, si existe."""
        if self._cache_simulator is None:
            return None
        return self._cache_simulator.stats

    def _msg_tokens(self, messages: Sequence[ChatMessage]) -> int:
        return estimate_messages_tokens(
            messages,
            overhead_tokens=self._overhead_tokens,
            reply_prime_tokens=self._reply_prime_tokens,
            chars_per_token=self._chars_per_token,
        )

    def _render_user_suffix(
        self,
        *,
        few_shot: Sequence[FewShotExample],
        chunks: Sequence[DocumentChunk],
        metadata_text: str,
        query: str,
    ) -> str:
        if not few_shot and not chunks and not metadata_text:
            return query

        sections: list[str] = []
        if few_shot:
            fs_body = "\n\n".join(format_few_shot_example(ex) for ex in few_shot)
            sections.append(f"### Few-Shot Examples\n{fs_body}")
        if chunks:
            docs_body = "\n".join(format_document_chunk(ch) for ch in chunks)
            sections.append(f"### Context Documents\n{docs_body}")
        if metadata_text:
            sections.append(f"### Turn Metadata\n{metadata_text}")
        sections.append(f"### Query\n{query}")
        return "\n\n".join(sections)

    def compile(
        self,
        query: str,
        *,
        history: Sequence[ChatMessage] = (),
        documents: Sequence[DocumentChunk] = (),
        turn_metadata: TurnMetadata | None = None,
        existing_memory: CompactedMemory | None = None,
        query_embedding: Sequence[float] | None = None,
    ) -> PromptBuildResult:
        """Compila y optimiza el prompt completo del turno bajo presupuesto estricto."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("`query` must be a non-empty string.")

        available_input_budget = self._max_context_tokens - self._max_output_tokens
        if available_input_budget <= 0:
            raise ContextBudgetError(
                f"No input budget available: max_context_tokens={self._max_context_tokens}, max_output_tokens={self._max_output_tokens}.",
                required_tokens=self._max_output_tokens,
                available_tokens=self._max_context_tokens,
                stage="budget_init",
            )

        tools_json = canonicalize_tools(self._tools)
        sys_parts: list[str] = []
        if self._system_prompt.strip():
            sys_parts.append(self._system_prompt)
        if tools_json:
            sys_parts.append(f"### Tools\n{tools_json}")
        static_sys_content = "\n\n".join(sys_parts)
        static_prefix_msgs: list[ChatMessage] = (
            [ChatMessage(role="system", content=static_sys_content)] if static_sys_content else []
        )

        metadata_text = "" if turn_metadata is None or turn_metadata.is_empty else turn_metadata.render()
        baseline_user_text = self._render_user_suffix(
            few_shot=(), chunks=(), metadata_text=metadata_text, query=query
        )
        baseline_user_msg = ChatMessage(role="user", content=baseline_user_text)

        mandatory_msgs = (*static_prefix_msgs, baseline_user_msg)
        mandatory_tokens = self._msg_tokens(mandatory_msgs)
        if mandatory_tokens > available_input_budget:
            raise ContextBudgetError(
                f"Mandatory prompt components ({mandatory_tokens} tokens) exceed available input budget ({available_input_budget} tokens).",
                required_tokens=mandatory_tokens,
                available_tokens=available_input_budget,
                stage="mandatory_minimum",
            )

        # Static base few-shot (placed in prefix when budget permits)
        base_fs_msgs: list[ChatMessage] = []
        kept_base_fs: list[FewShotExample] = []
        for ex in self._base_few_shot:
            pair = [
                ChatMessage(role="user", content=ex.user_input),
                ChatMessage(role="assistant", content=ex.assistant_output),
            ]
            candidate_msgs = (*static_prefix_msgs, *base_fs_msgs, *pair, baseline_user_msg)
            if self._msg_tokens(candidate_msgs) <= available_input_budget:
                base_fs_msgs.extend(pair)
                kept_base_fs.append(ex)

        prefix_messages = (*static_prefix_msgs, *base_fs_msgs)
        baseline_prefix_cost = self._msg_tokens((*prefix_messages, baseline_user_msg))
        elastic_remaining = available_input_budget - baseline_prefix_cost

        # Compute nominal targets for dynamic few-shot and docs so history compacts before starving them
        has_dyn_fs = bool(self._few_shot_pool) and self._max_few_shot > 0
        has_docs = bool(documents) and self._top_k_docs > 0
        target_fs = int(elastic_remaining * self._few_shot_budget_ratio) if has_dyn_fs else 0
        target_docs = int(elastic_remaining * self._docs_budget_ratio) if has_docs else 0
        history_cap = max(0, elastic_remaining - target_fs - target_docs)

        # Validate & process history (append-only until crossing history_cap, then compact)
        hist_pinned_sys, _ = group_atomic_history(history)
        hist_body_only = list(history[len(hist_pinned_sys) :])
        raw_mem_msg = (
            [ChatMessage(role="system", content=existing_memory.render())]
            if existing_memory is not None and not existing_memory.is_empty
            else []
        )

        def _history_marginal_tokens(msgs: Sequence[ChatMessage]) -> int:
            return sum(
                estimate_message_tokens(
                    m, overhead_tokens=self._overhead_tokens, chars_per_token=self._chars_per_token
                )
                for m in msgs
            )

        candidate_hist_msgs = [*hist_pinned_sys, *raw_mem_msg, *hist_body_only]
        compacted_memory: CompactedMemory | None = existing_memory
        trimmed_count = 0

        if _history_marginal_tokens(candidate_hist_msgs) <= history_cap:
            kept_history_msgs = tuple(candidate_hist_msgs)
        else:
            # Compact history within history_cap (adding reply_prime_tokens because compact_history counts full message seq)
            try:
                comp_res = compact_history(
                    history,
                    token_budget=history_cap + self._reply_prime_tokens,
                    recent_groups_to_keep=self._recent_history_groups,
                    existing_memory=existing_memory,
                    overhead_tokens=self._overhead_tokens,
                    reply_prime_tokens=self._reply_prime_tokens,
                    chars_per_token=self._chars_per_token,
                )
                kept_history_msgs = comp_res.messages
                compacted_memory = None if comp_res.memory.is_empty else comp_res.memory
                trimmed_count = max(0, len(hist_body_only) - sum(1 for m in comp_res.messages if m.role != "system"))
            except ContextBudgetError:
                # Tight fallback: try trimming history directly within elastic_remaining
                trimmed = trim_history_to_budget(
                    history,
                    token_budget=history_cap + self._reply_prime_tokens,
                    keep_last_group=False,
                    overhead_tokens=self._overhead_tokens,
                    reply_prime_tokens=self._reply_prime_tokens,
                    chars_per_token=self._chars_per_token,
                )
                kept_history_msgs = trimmed
                trimmed_count = max(0, len(history) - len(trimmed))

        # Recompute actual remaining tokens after history so unused history budget flows to docs/few-shot
        post_history_baseline = (*prefix_messages, *kept_history_msgs, baseline_user_msg)
        post_history_tokens = self._msg_tokens(post_history_baseline)
        if post_history_tokens > available_input_budget:
            # Hard safety trim if combined message framing pushed slightly over
            kept_history_msgs = ()
            trimmed_count = len(history)
            post_history_tokens = self._msg_tokens((*prefix_messages, baseline_user_msg))

        post_history_free = max(0, available_input_budget - post_history_tokens)

        # Allocate dynamic few-shot and documents from post_history_free
        if has_dyn_fs and has_docs:
            fs_budget = min(target_fs, max(0, post_history_free - 6))
        elif has_dyn_fs:
            fs_budget = max(0, post_history_free - 6)
        else:
            fs_budget = 0

        selected_dyn_fs: tuple[FewShotExample, ...] = ()
        if has_dyn_fs and fs_budget > 0:
            selected_dyn_fs = select_dynamic_few_shot(
                query,
                self._few_shot_pool,
                token_budget=fs_budget,
                max_examples=self._max_few_shot,
                min_similarity=self._min_few_shot_similarity,
                query_embedding=query_embedding,
                chars_per_token=self._chars_per_token,
            )

        # Compute exact remaining tokens available for documents after dynamic few-shot
        with_fs_text = self._render_user_suffix(
            few_shot=selected_dyn_fs, chunks=(), metadata_text=metadata_text, query=query
        )
        with_fs_tokens = self._msg_tokens(
            (*prefix_messages, *kept_history_msgs, ChatMessage(role="user", content=with_fs_text))
        )
        docs_budget = max(0, available_input_budget - with_fs_tokens - 6) if has_docs else 0

        positioned_docs: tuple[DocumentChunk, ...] = ()
        if has_docs and docs_budget > 0:
            positioned_docs = position_chunks_lost_in_middle(
                documents,
                top_k=self._top_k_docs,
                token_budget=docs_budget,
                min_relevance=self._min_doc_relevance,
                chars_per_token=self._chars_per_token,
            )

        # Final assembly + strict hard-budget guarantee loop (sheds middle docs then trailing few-shot if header overhead crossed 1-2 tokens)
        dyn_fs_list = list(selected_dyn_fs)
        docs_list = list(positioned_docs)

        while True:
            final_user_text = self._render_user_suffix(
                few_shot=dyn_fs_list,
                chunks=docs_list,
                metadata_text=metadata_text,
                query=query,
            )
            final_messages = (
                *prefix_messages,
                *kept_history_msgs,
                ChatMessage(role="user", content=final_user_text),
            )
            total_input_tokens = self._msg_tokens(final_messages)
            if total_input_tokens <= available_input_budget:
                break
            if docs_list:
                # Drop from the middle (lowest relevance zone) to preserve primacy & recency edges
                mid_idx = len(docs_list) // 2
                docs_list.pop(mid_idx)
            elif dyn_fs_list:
                dyn_fs_list.pop()
            else:
                raise ContextBudgetError(
                    f"Unable to satisfy hard input budget ({available_input_budget} tokens).",
                    required_tokens=total_input_tokens,
                    available_tokens=available_input_budget,
                    stage="final_budget_check",
                )

        # Build segment audit trail
        segments: list[PromptSegment] = []

        def _add_segment(name: str, kind: SegmentKind, content: str, cacheable: bool) -> None:
            segments.append(
                PromptSegment(
                    name=name,
                    kind=kind,
                    content=content,
                    token_count=estimate_tokens(content, chars_per_token=self._chars_per_token),
                    cacheable=cacheable,
                    position_index=len(segments),
                )
            )

        if self._system_prompt.strip():
            _add_segment("system_prompt", "system", self._system_prompt, True)
        if tools_json:
            _add_segment("tools", "tools", tools_json, True)
        if kept_base_fs:
            _add_segment(
                "base_few_shot",
                "few_shot",
                "\n\n".join(format_few_shot_example(ex) for ex in kept_base_fs),
                True,
            )
        if compacted_memory is not None and not compacted_memory.is_empty:
            _add_segment("compacted_memory", "memory", compacted_memory.render(), True)
        non_sys_history = [m for m in kept_history_msgs if m.role != "system"]
        if non_sys_history:
            hist_text = "\n".join(f"{m.role}: {m.content}" for m in non_sys_history)
            _add_segment("history", "history", hist_text, True)
        if dyn_fs_list:
            _add_segment(
                "dynamic_few_shot",
                "few_shot",
                "\n\n".join(format_few_shot_example(ex) for ex in dyn_fs_list),
                False,
            )
        if docs_list:
            _add_segment(
                "documents",
                "documents",
                "\n".join(format_document_chunk(ch) for ch in docs_list),
                False,
            )
        if metadata_text:
            _add_segment("turn_metadata", "metadata", metadata_text, False)
        _add_segment("query", "query", query, False)

        turn_cache_stats = (
            self._cache_simulator.evaluate_turn(final_messages)
            if self._cache_simulator is not None
            else None
        )

        return PromptBuildResult(
            messages=final_messages,
            segments=tuple(segments),
            total_input_tokens=total_input_tokens,
            max_output_tokens=self._max_output_tokens,
            max_context_tokens=self._max_context_tokens,
            available_input_budget=available_input_budget,
            selected_few_shot_ids=tuple(ex.example_id for ex in [*kept_base_fs, *dyn_fs_list]),
            selected_chunk_ids=tuple(ch.chunk_id for ch in docs_list),
            compacted_memory=compacted_memory,
            trimmed_message_count=trimmed_count,
            cache_stats=turn_cache_stats,
        )


PromptCompiler = PromptOptimizer
