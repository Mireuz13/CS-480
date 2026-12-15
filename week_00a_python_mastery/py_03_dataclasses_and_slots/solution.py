"""Solución de referencia para py_03: Inmutabilidad, Hashing y Memoria con Dataclasses y Slots."""
from __future__ import annotations

import sys
from collections.abc import Iterable
from dataclasses import dataclass


class UnoptimizedPromptRecord:
    """Línea base mutable con `__dict__` y sin `__slots__` para comparar memoria y seguridad."""

    def __init__(
        self,
        model: str,
        system_prompt: str,
        messages: list[str],
        temperature: float = 0.0,
    ) -> None:
        self.model = model
        self.system_prompt = system_prompt
        self.messages = messages
        self.temperature = temperature


def _normalize_str_tuple(raw: object, *, field_name: str) -> tuple[str, ...]:
    if isinstance(raw, (str, bytes)) or not isinstance(raw, Iterable):
        raise TypeError(f"{field_name} must be an iterable of strings, not {type(raw).__name__}.")
    items: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            raise TypeError(f"Each entry in {field_name} must be str, got {type(item).__name__}.")
        items.append(item)
    return tuple(items)


@dataclass(frozen=True, slots=True, order=True)
class CacheKey:
    """Clave de caché inmutable, ordenada y hashable."""

    model: str
    system_prompt: str
    messages: tuple[str, ...]
    temperature: float = 0.0

    def __post_init__(self) -> None:
        if not self.model.strip():
            raise ValueError("model must be a non-empty string.")
        if self.temperature < 0.0:
            raise ValueError("temperature must be >= 0.0.")
        normalized = _normalize_str_tuple(self.messages, field_name="messages")
        object.__setattr__(self, "messages", normalized)


@dataclass(frozen=True, slots=True, order=True)
class PromptRecord:
    """Registro inmutable de respuesta cacheada."""

    key: CacheKey
    response: str
    tokens_used: int
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.tokens_used < 0:
            raise ValueError("tokens_used must be >= 0.")
        normalized = _normalize_str_tuple(self.tags, field_name="tags")
        object.__setattr__(self, "tags", normalized)


def make_cache_key(
    model: str,
    system_prompt: str,
    messages: Iterable[str],
    temperature: float = 0.0,
) -> CacheKey:
    """Construye un `CacheKey` convirtiendo `messages` en una tupla inmutable."""
    normalized = _normalize_str_tuple(messages, field_name="messages")
    return CacheKey(
        model=model,
        system_prompt=system_prompt,
        messages=normalized,
        temperature=temperature,
    )


def measure_footprint_bytes(obj: object) -> int:
    """Retorna el tamaño en bytes de `obj` incluyendo su `__dict__` si existe."""
    total = sys.getsizeof(obj)
    obj_dict = getattr(obj, "__dict__", None)
    if obj_dict is not None:
        total += sys.getsizeof(obj_dict)
    return total


class PromptCache:
    """Caché determinista en memoria indexada por `CacheKey`."""

    def __init__(self) -> None:
        self._store: dict[CacheKey, PromptRecord] = {}

    def put(self, record: PromptRecord) -> None:
        self._store[record.key] = record

    def get(self, key: CacheKey) -> PromptRecord | None:
        return self._store.get(key)

    def __len__(self) -> int:
        return len(self._store)

    def __contains__(self, key: object) -> bool:
        return key in self._store
