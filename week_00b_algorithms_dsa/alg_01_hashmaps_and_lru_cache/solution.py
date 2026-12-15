"""Solución de referencia para alg_01: LRU Cache O(1) desde cero."""
from __future__ import annotations

from collections.abc import Hashable
from typing import Generic, TypeVar, cast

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
        if isinstance(capacity, bool) or capacity <= 0:
            raise ValueError("capacity must be an integer >= 1.")

        self._capacity: int = capacity
        self._map: dict[K, _Node[K, V]] = {}

        # Nodos centinela: _head.next es el MRU y _tail.prev es el LRU.
        self._head: _Node[K, V] = _Node(cast(K, None), cast(V, None))
        self._tail: _Node[K, V] = _Node(cast(K, None), cast(V, None))
        self._head.next = self._tail
        self._tail.prev = self._head

    @property
    def capacity(self) -> int:
        """Capacidad máxima del caché."""
        return self._capacity

    def _remove_node(self, node: _Node[K, V]) -> None:
        prev_node = node.prev
        next_node = node.next
        assert prev_node is not None and next_node is not None
        prev_node.next = next_node
        next_node.prev = prev_node
        node.prev = None
        node.next = None

    def _add_after_head(self, node: _Node[K, V]) -> None:
        first = self._head.next
        assert first is not None
        node.prev = self._head
        node.next = first
        self._head.next = node
        first.prev = node

    def _move_to_front(self, node: _Node[K, V]) -> None:
        self._remove_node(node)
        self._add_after_head(node)

    def _evict_lru(self) -> None:
        lru_node = self._tail.prev
        assert lru_node is not None and lru_node is not self._head
        self._remove_node(lru_node)
        del self._map[lru_node.key]

    def get(self, key: K) -> V | None:
        node = self._map.get(key)
        if node is None:
            return None
        self._move_to_front(node)
        return node.value

    def put(self, key: K, value: V) -> None:
        existing = self._map.get(key)
        if existing is not None:
            existing.value = value
            self._move_to_front(existing)
            return

        if len(self._map) >= self._capacity:
            self._evict_lru()

        node = _Node(key, value)
        self._map[key] = node
        self._add_after_head(node)

    def __len__(self) -> int:
        return len(self._map)

    def __contains__(self, key: object) -> bool:
        return key in self._map
