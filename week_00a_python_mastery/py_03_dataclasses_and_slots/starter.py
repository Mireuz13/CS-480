"""py_03: Inmutabilidad, Hashing y Memoria con Dataclasses y Slots (py_03_dataclasses_and_slots).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `CacheKey`, `PromptRecord`, `make_cache_key`, `measure_footprint_bytes` y `PromptCache`.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_03_dataclasses_and_slots/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Iterable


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


class CacheKey:
    """Clave de caché inmutable, ordenada y hashable con `@dataclass(frozen=True, slots=True, order=True)`."""

    model: str
    system_prompt: str
    messages: tuple[str, ...]
    temperature: float

    def __init__(
        self,
        model: str,
        system_prompt: str,
        messages: tuple[str, ...],
        temperature: float = 0.0,
    ) -> None:
        raise NotImplementedError(
            "TODO: Convierte CacheKey en @dataclass(frozen=True, slots=True, order=True)"
        )


class PromptRecord:
    """Registro de respuesta inmutable con `@dataclass(frozen=True, slots=True, order=True)`."""

    key: CacheKey
    response: str
    tokens_used: int
    tags: tuple[str, ...]

    def __init__(
        self,
        key: CacheKey,
        response: str,
        tokens_used: int,
        tags: tuple[str, ...] = (),
    ) -> None:
        raise NotImplementedError(
            "TODO: Convierte PromptRecord en @dataclass(frozen=True, slots=True, order=True)"
        )


def make_cache_key(
    model: str,
    system_prompt: str,
    messages: Iterable[str],
    temperature: float = 0.0,
) -> CacheKey:
    """Construye un `CacheKey` convirtiendo `messages` en una tupla inmutable."""
    raise NotImplementedError("TODO: Implementa make_cache_key en starter.py")


def measure_footprint_bytes(obj: object) -> int:
    """Retorna el tamaño en bytes de `obj` incluyendo su `__dict__` si existe."""
    raise NotImplementedError("TODO: Implementa measure_footprint_bytes en starter.py")


class PromptCache:
    """Caché determinista en memoria indexada por `CacheKey`."""

    def __init__(self) -> None:
        raise NotImplementedError("TODO: Implementa PromptCache.__init__ en starter.py")

    def put(self, record: PromptRecord) -> None:
        """Almacena o actualiza un `PromptRecord` usando `record.key`."""
        raise NotImplementedError("TODO: Implementa PromptCache.put en starter.py")

    def get(self, key: CacheKey) -> PromptRecord | None:
        """Recupera el `PromptRecord` asociado a `key` o `None` si no existe."""
        raise NotImplementedError("TODO: Implementa PromptCache.get en starter.py")

    def __len__(self) -> int:
        raise NotImplementedError("TODO: Implementa PromptCache.__len__ en starter.py")

    def __contains__(self, key: object) -> bool:
        raise NotImplementedError("TODO: Implementa PromptCache.__contains__ en starter.py")
