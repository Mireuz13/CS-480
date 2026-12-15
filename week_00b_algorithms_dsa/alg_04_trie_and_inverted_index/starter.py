"""alg_04: Trie de Prefijos e Índice Invertido (alg_04_trie_and_inverted_index).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `PrefixTrie` e `InvertedIndex` (con intersección y unión ordenada
de posting lists mediante el algoritmo de dos punteros).

Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_04_trie_and_inverted_index/test_solution.py -v
"""
from __future__ import annotations

import re
from collections.abc import Sequence

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Normaliza `text` a tokens alfanuméricos en minúsculas."""
    return _TOKEN_RE.findall(text.lower())


class PrefixTrie:
    """Árbol de prefijos (Trie) para búsqueda exacta y autocompletado determinista."""

    def __init__(self) -> None:
        """Inicializa el Trie vacío."""
        raise NotImplementedError("TODO: Implementa PrefixTrie.__init__ en starter.py")

    def insert(self, word: str) -> None:
        """Inserta `word` en el Trie (lanza `ValueError` si `word` está vacío)."""
        raise NotImplementedError("TODO: Implementa PrefixTrie.insert en starter.py")

    def search(self, word: str) -> bool:
        """Retorna `True` si `word` completa fue insertada en el Trie."""
        raise NotImplementedError("TODO: Implementa PrefixTrie.search en starter.py")

    def autocomplete(self, prefix: str, limit: int = 10) -> list[str]:
        """Retorna hasta `limit` palabras con prefijo `prefix` en orden lexicográfico.

        Raises:
            ValueError: Si `limit < 0` o es booleano.
        """
        raise NotImplementedError("TODO: Implementa PrefixTrie.autocomplete en starter.py")


class InvertedIndex:
    """Índice invertido con posting lists ordenadas e intersección en dos punteros."""

    def __init__(self) -> None:
        """Inicializa el índice invertido vacío."""
        raise NotImplementedError("TODO: Implementa InvertedIndex.__init__ en starter.py")

    def add_document(self, doc_id: str, text: str) -> None:
        """Tokeniza `text` con `tokenize` e indexa `doc_id` manteniendo posting lists ordenadas.

        Si `doc_id` ya existía, debe reemplazar sus términos anteriores limpiamente.

        Raises:
            ValueError: Si `doc_id` está vacío.
        """
        raise NotImplementedError("TODO: Implementa InvertedIndex.add_document en starter.py")

    def posting_list(self, term: str) -> list[str]:
        """Retorna una copia ordenada de la posting list para un término normalizado."""
        raise NotImplementedError("TODO: Implementa InvertedIndex.posting_list en starter.py")

    def search_and(self, terms: Sequence[str]) -> list[str]:
        """Retorna los `doc_id` ordenados que contienen todos los términos (intersección O(|A|+|B|))."""
        raise NotImplementedError("TODO: Implementa InvertedIndex.search_and en starter.py")

    def search_or(self, terms: Sequence[str]) -> list[str]:
        """Retorna los `doc_id` ordenados que contienen al menos uno de los términos."""
        raise NotImplementedError("TODO: Implementa InvertedIndex.search_or en starter.py")
