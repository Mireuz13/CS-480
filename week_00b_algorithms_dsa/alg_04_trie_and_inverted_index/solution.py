"""Solución de referencia para alg_04: Trie de Prefijos e Índice Invertido."""
from __future__ import annotations

import bisect
import re
from collections.abc import Sequence

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Normaliza `text` a tokens alfanuméricos en minúsculas."""
    return _TOKEN_RE.findall(text.lower())


class _TrieNode:
    """Nodo interno para `PrefixTrie`."""

    __slots__ = ("children", "is_end")

    def __init__(self) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.is_end: bool = False


class PrefixTrie:
    """Árbol de prefijos (Trie) para búsqueda exacta y autocompletado determinista."""

    def __init__(self) -> None:
        self._root = _TrieNode()

    def insert(self, word: str) -> None:
        if not word:
            raise ValueError("word must be a non-empty string.")
        node = self._root
        for ch in word:
            child = node.children.get(ch)
            if child is None:
                child = _TrieNode()
                node.children[ch] = child
            node = child
        node.is_end = True

    def _find_node(self, prefix: str) -> _TrieNode | None:
        node = self._root
        for ch in prefix:
            child = node.children.get(ch)
            if child is None:
                return None
            node = child
        return node

    def search(self, word: str) -> bool:
        if not word:
            return False
        node = self._find_node(word)
        return node is not None and node.is_end

    def autocomplete(self, prefix: str, limit: int = 10) -> list[str]:
        if isinstance(limit, bool) or limit < 0:
            raise ValueError("limit must be a non-negative integer.")
        if limit == 0:
            return []

        start_node = self._find_node(prefix)
        if start_node is None:
            return []

        results: list[str] = []
        path: list[str] = [prefix]

        def _dfs(node: _TrieNode) -> None:
            if len(results) >= limit:
                return
            if node.is_end:
                results.append("".join(path))
                if len(results) >= limit:
                    return
            for ch in sorted(node.children.keys()):
                path.append(ch)
                _dfs(node.children[ch])
                path.pop()
                if len(results) >= limit:
                    return

        _dfs(start_node)
        return results


def _intersect_two(left: list[str], right: list[str]) -> list[str]:
    """Intersección de dos posting lists ordenadas usando dos punteros en O(|L| + |R|)."""
    merged: list[str] = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        if left[i] == right[j]:
            merged.append(left[i])
            i += 1
            j += 1
        elif left[i] < right[j]:
            i += 1
        else:
            j += 1
    return merged


def _union_two(left: list[str], right: list[str]) -> list[str]:
    """Unión de dos posting lists ordenadas usando dos punteros en O(|L| + |R|)."""
    merged: list[str] = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        if left[i] == right[j]:
            merged.append(left[i])
            i += 1
            j += 1
        elif left[i] < right[j]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    if i < len(left):
        merged.extend(left[i:])
    if j < len(right):
        merged.extend(right[j:])
    return merged


class InvertedIndex:
    """Índice invertido con posting lists ordenadas e intersección en dos punteros."""

    def __init__(self) -> None:
        self._postings: dict[str, list[str]] = {}
        self._doc_tokens: dict[str, set[str]] = {}

    def _remove_doc(self, doc_id: str) -> None:
        old_tokens = self._doc_tokens.pop(doc_id, None)
        if not old_tokens:
            return
        for tok in old_tokens:
            plist = self._postings.get(tok)
            if plist is None:
                continue
            pos = bisect.bisect_left(plist, doc_id)
            if pos < len(plist) and plist[pos] == doc_id:
                plist.pop(pos)
            if not plist:
                del self._postings[tok]

    def add_document(self, doc_id: str, text: str) -> None:
        if not doc_id:
            raise ValueError("doc_id must be a non-empty string.")
        if doc_id in self._doc_tokens:
            self._remove_doc(doc_id)

        tokens = set(tokenize(text))
        self._doc_tokens[doc_id] = tokens
        for tok in tokens:
            plist = self._postings.setdefault(tok, [])
            bisect.insort(plist, doc_id)

    def posting_list(self, term: str) -> list[str]:
        tokens = tokenize(term)
        if len(tokens) != 1:
            return []
        return list(self._postings.get(tokens[0], []))

    def search_and(self, terms: Sequence[str]) -> list[str]:
        if not terms:
            return []

        normalized: list[str] = []
        seen: set[str] = set()
        for raw_term in terms:
            toks = tokenize(raw_term)
            if not toks:
                return []
            for tok in toks:
                if tok not in seen:
                    seen.add(tok)
                    normalized.append(tok)

        lists: list[list[str]] = []
        for tok in normalized:
            plist = self._postings.get(tok)
            if not plist:
                return []
            lists.append(plist)

        lists.sort(key=len)
        current = list(lists[0])
        for nxt in lists[1:]:
            current = _intersect_two(current, nxt)
            if not current:
                return []
        return current

    def search_or(self, terms: Sequence[str]) -> list[str]:
        if not terms:
            return []

        lists: list[list[str]] = []
        seen: set[str] = set()
        for raw_term in terms:
            for tok in tokenize(raw_term):
                if tok in seen:
                    continue
                seen.add(tok)
                plist = self._postings.get(tok)
                if plist:
                    lists.append(plist)

        if not lists:
            return []

        current = list(lists[0])
        for nxt in lists[1:]:
            current = _union_two(current, nxt)
        return current
