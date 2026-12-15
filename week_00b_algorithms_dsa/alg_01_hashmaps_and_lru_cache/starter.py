"""alg_01: LRU Cache O(1) desde cero (alg_01_hashmaps_and_lru_cache).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `LRUCache[K, V]` usando un `dict` y una lista doblemente enlazada
con nodos centinela `head` (MRU) y `tail` (LRU).
PROHIBIDO usar `collections.OrderedDict` o `functools.lru_cache`.

Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_01_hashmaps_and_lru_cache/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Hashable
from typing import Generic, TypeVar

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


class _Node(Generic[K, V]):
    """Nodo de lista doblemente enlazada para almacenar pares clave-valor."""

    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key: K, value: V) -> None:
        self.key: K = key
        self.value: V = value
        self.prev: _Node[K, V] | None = None
        self.next: _Node[K, V] | None = None


class LRUCache(Generic[K, V]):
    """Caché Least Recently Used (LRU) con complejidad temporal O(1)."""

    def __init__(self, capacity: int) -> None:
        """Inicializa el caché con capacidad máxima `capacity >= 1`.

        Raises:
            ValueError: Si `capacity <= 0` o es un booleano.
        """
        raise NotImplementedError("TODO: Implementa LRUCache.__init__ en starter.py")

    @property
    def capacity(self) -> int:
        """Capacidad máxima del caché."""
        raise NotImplementedError("TODO: Implementa LRUCache.capacity en starter.py")

    def get(self, key: K) -> V | None:
        """Obtiene el valor de `key` en O(1) y lo marca como más recientemente usado (MRU).

        Retorna `None` si `key` no existe en el caché.
        """
        raise NotImplementedError("TODO: Implementa LRUCache.get en starter.py")

    def put(self, key: K, value: V) -> None:
        """Inserta o actualiza `(key, value)` en O(1), marcándolo como MRU.

        Si el caché está lleno y `key` es nueva, expulsa primero la entrada LRU.
        """
        raise NotImplementedError("TODO: Implementa LRUCache.put en starter.py")

    def __len__(self) -> int:
        """Retorna la cantidad actual de entradas en el caché en O(1)."""
        raise NotImplementedError("TODO: Implementa LRUCache.__len__ en starter.py")

    def __contains__(self, key: object) -> bool:
        """Retorna `True` si `key` está en el caché en O(1), sin alterar el orden LRU."""
        raise NotImplementedError("TODO: Implementa LRUCache.__contains__ en starter.py")
