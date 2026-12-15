"""MP2 (Proyecto 04): Make the Prompt Earn Its Tokens (`mp02_prompt_token_efficiency`).

Semana: week_02_context_engineering | Alcance: 20 pasos · ~2h
Implementa las funciones y clases por etapas respetando estrictamente los contratos,
type hints e invariantes especificados en `README.md`.

Ejecuta:
    .venv/bin/pytest week_02_context_engineering/mp02_prompt_token_efficiency -p no:cacheprovider -v -m "not live"
"""
from __future__ import annotations

import copy
import math
from collections.abc import Callable, Sequence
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


def estimate_tokens(text: str, *, chars_per_token: float = DEFAULT_CHARS_PER_TOKEN) -> int:
    """Estima el número de tokens de `text` de forma determinista y segura para presupuestos.

    Reglas:
    - Valida `isinstance(text, str)` y `chars_per_token > 0` finito.
    - Retorna `0` para cadena vacía `""`.
    - Segmenta `text` en piezas léxicas (`r"\\s*\\S+|\\s+"`) y divide cada pieza en
      sub-bloques de hasta `chars_per_token` bytes UTF-8 (`ceil(len(piece_bytes) / chars_per_token)`),
      capturando expansión multibyte (emojis/acentos) y palabras cortas separadas por espacio.
    """
    raise NotImplementedError("TODO (Etapa 1): Implementa estimate_tokens en starter.py")


def estimate_message_tokens(
    message: ChatMessage,
    *,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> int:
    """Calcula los tokens de un `ChatMessage` incluyendo overhead de framing y `tool_calls`."""
    raise NotImplementedError("TODO (Etapa 1): Implementa estimate_message_tokens en starter.py")


def estimate_messages_tokens(
    messages: Sequence[ChatMessage],
    *,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> int:
    """Calcula el total de tokens de una secuencia de mensajes (`0` si está vacía)."""
    raise NotImplementedError("TODO (Etapa 1): Implementa estimate_messages_tokens en starter.py")


def tokenize_for_cache(
    messages: Sequence[ChatMessage],
    *,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> tuple[str, ...]:
    """Convierte `messages` en una secuencia determinista de tokens para simular KV-Cache.

    Invariante obligatorio:
    - `len(tokenize_for_cache(messages, ...)) == estimate_messages_tokens(messages, ...)`
    - Modificar únicamente el sufijo de un mensaje o añadir mensajes al final preserva
      intactos todos los tokens del prefijo previo desde el índice `0`.
    """
    raise NotImplementedError("TODO (Etapa 1): Implementa tokenize_for_cache en starter.py")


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

    @property
    def stats(self) -> PromptCacheStats:
        """Retorna las estadísticas acumuladas de caché desde el inicio o último `reset()`."""
        raise NotImplementedError("TODO (Etapa 1): Implementa PrefixCacheSimulator.stats en starter.py")

    def reset(self) -> None:
        """Reinicia la caché almacenada y los contadores acumulados."""
        raise NotImplementedError("TODO (Etapa 1): Implementa PrefixCacheSimulator.reset en starter.py")

    def evaluate_turn(self, messages: Sequence[ChatMessage]) -> PromptCacheStats:
        """Evalúa un turno contra la caché actual, actualiza LRU y retorna sus métricas."""
        raise NotImplementedError(
            "TODO (Etapa 1): Implementa PrefixCacheSimulator.evaluate_turn en starter.py"
        )

    def evaluate_sequence(
        self, turns: Sequence[Sequence[ChatMessage]]
    ) -> PromptCacheStats:
        """Evalúa secuencialmente una serie de turnos y retorna métricas acumuladas."""
        raise NotImplementedError(
            "TODO (Etapa 1): Implementa PrefixCacheSimulator.evaluate_sequence en starter.py"
        )


# ---------------------------------------------------------------------------
# Etapa 2: History Trimming & Compaction (System + Atomic Tool Pairs + Decisions)
# ---------------------------------------------------------------------------


def group_atomic_history(
    messages: Sequence[ChatMessage],
) -> tuple[tuple[ChatMessage, ...], list[tuple[ChatMessage, ...]]]:
    """Separa los mensajes `system` iniciales y agrupa bloques atómicos de conversación.

    Reglas:
    - Todos los mensajes iniciales `role == "system"` quedan fijados en el primer elemento.
    - Cada `assistant` con `tool_calls` no vacío se agrupa junto con todas sus respuestas
      consecutivas `role == "tool"` formando una unidad indivisible.
    - Lanza `ValueError` si hay un mensaje `role == "tool"` huérfano, duplicado o faltante.
    """
    raise NotImplementedError("TODO (Etapa 2): Implementa group_atomic_history en starter.py")


def trim_history_to_budget(
    messages: Sequence[ChatMessage],
    *,
    token_budget: int,
    keep_last_group: bool = True,
    overhead_tokens: int = DEFAULT_MESSAGE_OVERHEAD_TOKENS,
    reply_prime_tokens: int = DEFAULT_REPLY_PRIME_TOKENS,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> tuple[ChatMessage, ...]:
    """Recorta los grupos atómicos más antiguos manteniendo intactos `system` y bloques tool.

    Lanza `ContextBudgetError` si los elementos obligatorios (`system` y, cuando
    `keep_last_group=True`, el último grupo atómico) superan `token_budget`.
    """
    raise NotImplementedError("TODO (Etapa 2): Implementa trim_history_to_budget en starter.py")


def extract_structured_memory(
    messages: Sequence[ChatMessage],
    *,
    existing_memory: CompactedMemory | None = None,
    max_tokens: int | None = None,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> CompactedMemory:
    """Extrae determinísticamente decisiones, restricciones, hechos y tareas pendientes.

    Si `existing_memory` se provee, fusiona y deduplica sin apilar bloques redundantes.
    Si `max_tokens` está definido, poda primero hechos y tareas antes que restricciones y decisiones.
    """
    raise NotImplementedError("TODO (Etapa 2): Implementa extract_structured_memory en starter.py")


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
    raise NotImplementedError("TODO (Etapa 2): Implementa compact_history en starter.py")


# ---------------------------------------------------------------------------
# Etapa 3: Dynamic Few-Shot & Lost-in-the-Middle Edge Positioning
# ---------------------------------------------------------------------------


def compute_text_similarity(
    query: str,
    text: str,
    *,
    tags: Sequence[str] = (),
) -> float:
    """Calcula similitud coseno léxica determinista en `[0.0, 1.0]` entre `query` y `text + tags`."""
    raise NotImplementedError("TODO (Etapa 3): Implementa compute_text_similarity en starter.py")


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
    """Selecciona dinámicamente los ejemplos `few-shot` más relevantes dentro de `token_budget`.

    Reglas:
    - Filtra ejemplos con similitud `< min_similarity` y deduplica por ID/contenido.
    - Ordena por similitud descendente y evalúa con salto (`continue`, no `break`) si un
      candidato excede el presupuesto restante para no desperdiciar espacio útil.
    """
    raise NotImplementedError("TODO (Etapa 3): Implementa select_dynamic_few_shot en starter.py")


def position_chunks_lost_in_middle(
    chunks: Sequence[DocumentChunk],
    *,
    top_k: int | None = None,
    token_budget: int | None = None,
    min_relevance: float = 0.0,
    chars_per_token: float = DEFAULT_CHARS_PER_TOKEN,
) -> tuple[DocumentChunk, ...]:
    """Filtra, trunca (`top_k` / `token_budget`) y reordena chunks hacia los extremos `[1, 3, ..., 4, 2]`.

    Basado en Liu et al. (2023) *Lost in the Middle*:
    - Rank #1 queda en el índice `0` (*primacy*).
    - Rank #2 queda en el índice `-1` (*recency*).
    - Los ítems de menor relevancia quedan relegados al centro de la lista.
    """
    raise NotImplementedError(
        "TODO (Etapa 3): Implementa position_chunks_lost_in_middle en starter.py"
    )


def estimate_u_curve_accuracy(
    ordered_chunks: Sequence[DocumentChunk],
    *,
    gold_chunk_id: str,
) -> float:
    """Estima la exactitud esperada según la curva empírica U de Liu et al. (2023).

    Referencia (GPT-3.5-Turbo Tabla 1 & Fig. 5):
    - Si `gold_chunk_id` fue descartado: retorna `0.561` (*closed-book baseline*).
    - Si hay exactamente 1 documento con la respuesta: retorna `0.883` (*oracle*).
    - Para `n >= 2` documentos y posición relativa `p = idx / (n - 1)`:
      `0.628 * p^2 - 0.754 * p + 0.758` (`0.758` inicio, `0.538` medio, `0.632` final).
    """
    raise NotImplementedError("TODO (Etapa 3): Implementa estimate_u_curve_accuracy en starter.py")


# ---------------------------------------------------------------------------
# Etapa 4: End-to-End PromptOptimizer / PromptCompiler
# ---------------------------------------------------------------------------


def canonicalize_tools(tools: Sequence[ToolSpec]) -> str:
    """Serializa herramientas ordenadas determinísticamente para preservar el KV-Cache."""
    raise NotImplementedError("TODO (Etapa 4): Implementa canonicalize_tools en starter.py")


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
        raise NotImplementedError("TODO (Etapa 4): Implementa PromptOptimizer.cache_stats en starter.py")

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
        """Compila y optimiza el prompt completo del turno bajo presupuesto estricto.

        Orden de layout obligatorio:
        1. Prefijo estático cacheable: `[system_prompt + tools]`, `[base_few_shot]`
        2. Sesión append-only: `[compacted_memory]`, `[history reciente]`
        3. Sufijo dinámico por turno: `[dynamic_few_shot]`, `[docs extremos]`, `[metadata]`, `[query]`
        """
        raise NotImplementedError("TODO (Etapa 4): Implementa PromptOptimizer.compile en starter.py")


PromptCompiler = PromptOptimizer
