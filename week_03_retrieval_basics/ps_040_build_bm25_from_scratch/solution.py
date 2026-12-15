"""Solución de referencia para #40: Build BM25 From Scratch."""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

_TOKEN_RE = re.compile(r"\w+")


@dataclass(frozen=True, slots=True)
class BM25Result:
    """Resultado individual rankeado por BM25."""

    doc_id: str
    score: float
    rank: int


def tokenize(text: str) -> list[str]:
    """Normaliza `text` a minúsculas y extrae tokens léxicos (`\\w+`)."""
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a str, got {type(text).__name__}.")
    return _TOKEN_RE.findall(text.lower())


class BM25Index:
    """Índice léxico Okapi BM25 con IDF de Robertson–Sparck Jones estabilizado."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        if (
            isinstance(k1, bool)
            or not isinstance(k1, (int, float))
            or not math.isfinite(k1)
            or k1 < 0.0
        ):
            raise ValueError(f"`k1` must be a finite number >= 0.0, got {k1!r}.")
        if (
            isinstance(b, bool)
            or not isinstance(b, (int, float))
            or not math.isfinite(b)
            or not (0.0 <= b <= 1.0)
        ):
            raise ValueError(f"`b` must be a finite number in [0.0, 1.0], got {b!r}.")

        self._k1 = float(k1)
        self._b = float(b)
        self._doc_ids: list[str] = []
        self._doc_term_freqs: dict[str, Counter[str]] = {}
        self._doc_lengths: dict[str, int] = {}
        self._doc_freqs: Counter[str] = Counter()
        self._idf_table: dict[str, float] = {}
        self._avgdl: float = 0.0

    def __len__(self) -> int:
        return len(self._doc_ids)

    @property
    def avgdl(self) -> float:
        """Longitud promedio (en tokens) de los documentos del corpus."""
        return self._avgdl

    def fit(
        self,
        documents: Sequence[tuple[str, str]] | Mapping[str, str],
    ) -> BM25Index:
        """Indexa el corpus `(doc_id, text)` calculando `df`, `dl`, `avgdl` e IDF estabilizado."""
        pairs = list(documents.items()) if isinstance(documents, Mapping) else list(documents)

        doc_ids: list[str] = []
        term_freqs: dict[str, Counter[str]] = {}
        doc_lengths: dict[str, int] = {}
        doc_freqs: Counter[str] = Counter()
        seen: set[str] = set()
        total_tokens = 0

        for doc_id, text in pairs:
            if not isinstance(doc_id, str) or not doc_id:
                raise ValueError(f"Each `doc_id` must be a non-empty str, got {doc_id!r}.")
            if doc_id in seen:
                raise ValueError(f"Duplicate `doc_id` in corpus: {doc_id!r}.")
            seen.add(doc_id)

            tokens = tokenize(text)
            tf_counter = Counter(tokens)
            dl = len(tokens)

            doc_ids.append(doc_id)
            term_freqs[doc_id] = tf_counter
            doc_lengths[doc_id] = dl
            total_tokens += dl
            for unique_term in tf_counter:
                doc_freqs[unique_term] += 1

        num_docs = len(doc_ids)
        self._doc_ids = doc_ids
        self._doc_term_freqs = term_freqs
        self._doc_lengths = doc_lengths
        self._doc_freqs = doc_freqs
        self._avgdl = (total_tokens / num_docs) if num_docs > 0 else 0.0
        self._idf_table = {
            term: math.log(1.0 + (num_docs - df + 0.5) / (df + 0.5))
            for term, df in doc_freqs.items()
        }
        return self

    def idf(self, term: str) -> float:
        """Retorna el IDF estabilizado para `term`, o `0.0` si es OOV o el corpus está vacío."""
        tokens = tokenize(term)
        if len(tokens) != 1 or not self._doc_ids:
            return 0.0
        return self._idf_table.get(tokens[0], 0.0)

    def score(self, doc_id: str, query: str) -> float:
        """Calcula el puntaje BM25 exacto de `doc_id` frente a `query`."""
        if doc_id not in self._doc_lengths:
            raise KeyError(f"Unknown `doc_id`: {doc_id!r}.")

        query_tokens = tokenize(query)
        dl = self._doc_lengths[doc_id]
        if not query_tokens or dl == 0 or self._avgdl == 0.0:
            return 0.0

        tf_map = self._doc_term_freqs[doc_id]
        length_norm = 1.0 - self._b + self._b * (dl / self._avgdl)

        total = 0.0
        for term in query_tokens:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            idf_val = self._idf_table.get(term, 0.0)
            denom = tf + self._k1 * length_norm
            if denom > 0.0:
                total += idf_val * (tf * (self._k1 + 1.0)) / denom
        return total

    def search(
        self,
        query: str,
        k: int = 5,
        *,
        include_zero_scores: bool = False,
    ) -> list[BM25Result]:
        """Retorna el Top-K ordenado descendentemente por `score` y `doc_id` ascendente."""
        if k <= 0 or not self._doc_ids:
            return []

        query_tokens = tokenize(query)
        if not query_tokens or self._avgdl == 0.0:
            if not include_zero_scores:
                return []
            ordered_ids = sorted(self._doc_ids)[:k]
            return [
                BM25Result(doc_id=doc_id, score=0.0, rank=rank)
                for rank, doc_id in enumerate(ordered_ids, start=1)
            ]

        scored: list[tuple[str, float]] = []
        for doc_id in self._doc_ids:
            doc_score = self.score(doc_id, query)
            if doc_score > 0.0 or include_zero_scores:
                scored.append((doc_id, doc_score))

        scored.sort(key=lambda item: (-item[1], item[0]))
        return [
            BM25Result(doc_id=doc_id, score=doc_score, rank=rank)
            for rank, (doc_id, doc_score) in enumerate(scored[:k], start=1)
        ]
