"""Solución de referencia para #71: Lay Out the Prompt So the Cache Hits."""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

_CACHE_TOKEN_RE = re.compile(r"\w+|[^\w\s]")


@dataclass(frozen=True, slots=True)
class PromptExample:
    """Ejemplo few-shot base incluido como parte del prefijo compartido."""

    input_text: str
    output_text: str


@dataclass(frozen=True, slots=True)
class PromptRequest:
    """Solicitud completa con partes estáticas, historial y metadatos dinámicos por petición."""

    system_instructions: str
    tools: Sequence[Mapping[str, Any]]
    base_examples: Sequence[PromptExample] = ()
    conversation_history: Sequence[Mapping[str, str]] = ()
    timestamp: str = ""
    request_id: str = ""
    user_name: str = ""
    dynamic_context: str = ""
    user_query: str = ""


@dataclass(frozen=True, slots=True)
class CacheLookupStats:
    """Resultado de una búsqueda/inserción en el simulador de KV-cache."""

    total_tokens: int
    cached_tokens: int
    uncached_tokens: int
    hit_rate: float


@dataclass(frozen=True, slots=True)
class CacheSimulationReport:
    """Métricas agregadas de una carga de trabajo sobre el simulador de KV-cache."""

    total_requests: int
    total_tokens: int
    total_cached_tokens: int
    total_uncached_tokens: int
    overall_hit_rate: float
    warm_hit_rate: float
    per_request: tuple[CacheLookupStats, ...]
    effective_cost_ratio: float


def tokenize_for_cache(text: str) -> list[str]:
    """Tokenizador determinista de palabras y signos para simular bloques de KV-cache."""
    if not isinstance(text, str):
        raise ValueError("`text` must be a string.")
    return _CACHE_TOKEN_RE.findall(text)


class PrefixKVCacheSimulator:
    """Simulador determinista de KV-cache por bloques de prefijo exactos desde el token 0."""

    def __init__(self, *, block_size: int = 16, min_cache_tokens: int = 64) -> None:
        if isinstance(block_size, bool) or block_size <= 0:
            raise ValueError("`block_size` must be a positive integer.")
        if isinstance(min_cache_tokens, bool) or min_cache_tokens < 0:
            raise ValueError("`min_cache_tokens` must be non-negative.")
        self.block_size = block_size
        self.min_cache_tokens = min_cache_tokens
        self._trie: dict[tuple[str, ...], dict[Any, Any]] = {}

    def reset(self) -> None:
        """Limpia todos los bloques almacenados en caché."""
        self._trie.clear()

    def lookup_and_insert(self, prompt_text: str) -> CacheLookupStats:
        """Cuenta tokens cuyo prefijo por bloques coincide desde token 0 y almacena el resto."""
        tokens = tokenize_for_cache(prompt_text)
        total = len(tokens)
        if total == 0:
            return CacheLookupStats(
                total_tokens=0,
                cached_tokens=0,
                uncached_tokens=0,
                hit_rate=0.0,
            )

        node = self._trie
        matched_tokens = 0
        pos = 0
        while pos + self.block_size <= total:
            block = tuple(tokens[pos : pos + self.block_size])
            nxt = node.get(block)
            if nxt is None:
                break
            matched_tokens += self.block_size
            node = nxt
            pos += self.block_size

        while pos + self.block_size <= total:
            block = tuple(tokens[pos : pos + self.block_size])
            nxt = {}
            node[block] = nxt
            node = nxt
            pos += self.block_size

        effective_cached = matched_tokens if matched_tokens >= self.min_cache_tokens else 0
        uncached = total - effective_cached
        return CacheLookupStats(
            total_tokens=total,
            cached_tokens=effective_cached,
            uncached_tokens=uncached,
            hit_rate=effective_cached / total,
        )


def _canonicalize_value(value: Any) -> Any:
    """Ordena recursivamente claves de diccionarios para serialización JSON determinista."""
    if isinstance(value, Mapping):
        return {str(k): _canonicalize_value(value[k]) for k in sorted(value.keys(), key=str)}
    if isinstance(value, list):
        return [_canonicalize_value(item) for item in value]
    if isinstance(value, tuple):
        return [_canonicalize_value(item) for item in value]
    return value


def canonicalize_tools(tools: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Normaliza recursivamente las claves y ordena herramientas canónicamente por `name`."""
    normalized: list[dict[str, Any]] = []
    for tool in tools:
        canon = _canonicalize_value(dict(tool))
        if isinstance(canon, dict):
            normalized.append(canon)
    return sorted(
        normalized,
        key=lambda t: (
            str(t.get("name", "")),
            json.dumps(t, ensure_ascii=False, sort_keys=True),
        ),
    )


def extract_static_prefix(request: PromptRequest) -> str:
    """Construye el prefijo 100% estático e idéntico entre peticiones (token 0 en adelante)."""
    tools_payload = json.dumps(
        canonicalize_tools(request.tools),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    )
    examples_block = "\n".join(
        f"Example {idx + 1}: {ex.input_text} => {ex.output_text}"
        for idx, ex in enumerate(request.base_examples)
    )
    return (
        f"[SYSTEM INSTRUCTIONS]\n{request.system_instructions}\n\n"
        f"[TOOLS]\n{tools_payload}\n\n"
        f"[BASE EXAMPLES]\n{examples_block}"
    )


def build_cached_prompt(request: PromptRequest) -> str:
    """Coloca el prefijo estático primero, historial append-only después y datos volátiles al final."""
    static_prefix = extract_static_prefix(request)
    history_block = "\n".join(
        f"{turn.get('role', 'user')}: {turn.get('content', '')}"
        for turn in request.conversation_history
    )
    return (
        f"{static_prefix}\n\n"
        f"[CONVERSATION HISTORY]\n{history_block}\n\n"
        f"[DYNAMIC REQUEST CONTEXT]\n"
        f"timestamp={request.timestamp}\n"
        f"request_id={request.request_id}\n"
        f"user_name={request.user_name}\n"
        f"dynamic_context={request.dynamic_context}\n\n"
        f"[USER QUERY]\n{request.user_query}"
    )


def simulate_cache_workload(
    requests: Sequence[PromptRequest],
    *,
    simulator: PrefixKVCacheSimulator | None = None,
    builder: Callable[[PromptRequest], str] | None = None,
    cached_token_weight: float = 0.1,
) -> CacheSimulationReport:
    """Ejecuta una secuencia de peticiones sobre `PrefixKVCacheSimulator` y calcula métricas."""
    if not requests:
        raise ValueError("`requests` must be non-empty.")
    if isinstance(cached_token_weight, bool) or not (0.0 <= float(cached_token_weight) <= 1.0):
        raise ValueError("`cached_token_weight` must be between 0.0 and 1.0.")

    sim = simulator if simulator is not None else PrefixKVCacheSimulator()
    prompt_fn = builder if builder is not None else build_cached_prompt

    stats_list: list[CacheLookupStats] = []
    for req in requests:
        prompt_text = prompt_fn(req)
        stats_list.append(sim.lookup_and_insert(prompt_text))

    total_tokens = sum(s.total_tokens for s in stats_list)
    total_cached = sum(s.cached_tokens for s in stats_list)
    total_uncached = sum(s.uncached_tokens for s in stats_list)
    overall_hit = (total_cached / total_tokens) if total_tokens > 0 else 0.0

    warm_stats = stats_list[1:]
    warm_total = sum(s.total_tokens for s in warm_stats)
    warm_cached = sum(s.cached_tokens for s in warm_stats)
    warm_hit = (warm_cached / warm_total) if warm_total > 0 else 0.0

    effective_tokens = total_uncached + float(cached_token_weight) * total_cached
    cost_ratio = (effective_tokens / total_tokens) if total_tokens > 0 else 1.0

    return CacheSimulationReport(
        total_requests=len(stats_list),
        total_tokens=total_tokens,
        total_cached_tokens=total_cached,
        total_uncached_tokens=total_uncached,
        overall_hit_rate=overall_hit,
        warm_hit_rate=warm_hit,
        per_request=tuple(stats_list),
        effective_cost_ratio=cost_ratio,
    )
