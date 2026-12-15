"""Solución de referencia para MP3 Parte 1 (Proyecto 03): Search the Problem Catalog.

Implementa un motor de búsqueda híbrido completo con:
- Chunker consciente de fronteras y bloques cercados con trazabilidad exacta (`raw[start:end]`).
- Índice léxico Okapi BM25 desde cero (saturación TF, normalización por longitud, IDF > 0).
- Índice vectorial denso en NumPy con normalización L2 segura ante vectores nulos.
- Fusión híbrida Reciprocal Rank Fusion (RRF) con deduplicación por `doc_id`.
- *Hot-swapping* atómico de snapshots de índice sin reiniciar el cliente (Paper 02: RAG).
- Evaluación científica con `Recall@k`, `MRR` y comparación de ablación entre ramas.
"""
from __future__ import annotations

import math
import re
import threading
from bisect import bisect_right
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np
from numpy.typing import NDArray

RetrieverMode = Literal["bm25", "dense", "hybrid"]
VALID_RETRIEVERS: frozenset[str] = frozenset({"bm25", "dense", "hybrid"})

_TOKEN_RE = re.compile(r"\w+")
_FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
_HEADING_RE = re.compile(r"^[ \t]{0,3}(#{1,6})[ \t]+(.+?)\s*$")
_SENTENCE_END_RE = re.compile(r"[.!?](?=\s|$)")


def _require_non_neg_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"`{name}` must be a non-negative integer, got {value!r}.")
    return value


def _require_positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"`{name}` must be an integer > 0, got {value!r}.")
    return value


def _require_non_neg_float(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"`{name}` must be a finite non-negative number, got {value!r}.")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        raise ValueError(f"`{name}` must be a finite non-negative number, got {value!r}.")
    return numeric


def _require_unit_float(value: float, name: str) -> float:
    numeric = _require_non_neg_float(value, name)
    if numeric > 1.0:
        raise ValueError(f"`{name}` must be between 0.0 and 1.0, got {value!r}.")
    return numeric


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    """Documento crudo del catálogo de problemas o base de conocimiento."""

    doc_id: str
    title: str
    content: str
    tags: tuple[str, ...] = ()
    source: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.doc_id, str) or not self.doc_id.strip():
            raise ValueError("`doc_id` must be a non-empty string.")
        if not isinstance(self.title, str):
            raise ValueError("`title` must be a string.")
        if not isinstance(self.content, str):
            raise ValueError("`content` must be a string.")
        if not isinstance(self.tags, tuple) or not all(isinstance(t, str) for t in self.tags):
            raise ValueError("`tags` must be a tuple of strings.")
        if not isinstance(self.source, str):
            raise ValueError("`source` must be a string.")


@dataclass(frozen=True, slots=True)
class IndexedChunk:
    """Fragmento indexado con trazabilidad exacta (*provenance*) hacia su `CatalogEntry`."""

    chunk_id: str
    doc_id: str
    chunk_index: int
    text: str
    char_start: int
    char_end: int
    section: str = ""
    title: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.chunk_id, str) or not self.chunk_id.strip():
            raise ValueError("`chunk_id` must be a non-empty string.")
        if not isinstance(self.doc_id, str) or not self.doc_id.strip():
            raise ValueError("`doc_id` must be a non-empty string.")
        _require_non_neg_int(self.chunk_index, "chunk_index")
        if not isinstance(self.text, str):
            raise ValueError("`text` must be a string.")
        _require_non_neg_int(self.char_start, "char_start")
        _require_non_neg_int(self.char_end, "char_end")
        if self.char_end < self.char_start:
            raise ValueError("`char_end` must be >= `char_start`.")
        if len(self.text) != self.char_end - self.char_start:
            raise ValueError("`len(text)` must equal `char_end - char_start`.")
        if not isinstance(self.section, str):
            raise ValueError("`section` must be a string.")
        if not isinstance(self.title, str):
            raise ValueError("`title` must be a string.")


@dataclass(frozen=True, slots=True)
class SearchHit:
    """Resultado normalizado emitido por BM25, búsqueda densa o fusión híbrida RRF."""

    doc_id: str
    chunk_id: str
    score: float
    rank: int
    text: str
    section: str = ""
    title: str = ""
    char_start: int = 0
    char_end: int = 0
    retriever: RetrieverMode = "hybrid"
    bm25_rank: int | None = None
    dense_rank: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.doc_id, str) or not self.doc_id.strip():
            raise ValueError("`doc_id` must be a non-empty string.")
        if not isinstance(self.chunk_id, str) or not self.chunk_id.strip():
            raise ValueError("`chunk_id` must be a non-empty string.")
        if (
            isinstance(self.score, bool)
            or not isinstance(self.score, (int, float))
            or not math.isfinite(float(self.score))
        ):
            raise ValueError(f"`score` must be a finite number, got {self.score!r}.")
        _require_positive_int(self.rank, "rank")
        if not isinstance(self.text, str):
            raise ValueError("`text` must be a string.")
        if not isinstance(self.section, str):
            raise ValueError("`section` must be a string.")
        if not isinstance(self.title, str):
            raise ValueError("`title` must be a string.")
        _require_non_neg_int(self.char_start, "char_start")
        _require_non_neg_int(self.char_end, "char_end")
        if self.char_end < self.char_start:
            raise ValueError("`char_end` must be >= `char_start`.")
        if self.retriever not in VALID_RETRIEVERS:
            raise ValueError(
                f"Invalid retriever {self.retriever!r}; expected one of {sorted(VALID_RETRIEVERS)}."
            )
        if self.bm25_rank is not None:
            _require_positive_int(self.bm25_rank, "bm25_rank")
        if self.dense_rank is not None:
            _require_positive_int(self.dense_rank, "dense_rank")


@dataclass(frozen=True, slots=True)
class EvalMetrics:
    """Resumen científico de evaluación sobre un conjunto de consultas y qrels."""

    recall_at_k: float
    mrr: float
    k: int
    num_queries: int
    skipped_queries: int = 0

    def __post_init__(self) -> None:
        _require_unit_float(self.recall_at_k, "recall_at_k")
        _require_unit_float(self.mrr, "mrr")
        _require_positive_int(self.k, "k")
        _require_non_neg_int(self.num_queries, "num_queries")
        _require_non_neg_int(self.skipped_queries, "skipped_queries")


class Embedder(Protocol):
    """Protocolo desacoplado tipo bi-encoder (DPR / SentenceTransformers) para índice denso."""

    def embed_texts(self, texts: Sequence[str]) -> NDArray[np.float64]:
        """Codifica un lote de pasajes en una matriz 2D `(N, D)`."""
        ...

    def embed_query(self, query: str) -> NDArray[np.float64]:
        """Codifica una consulta en un vector 1D `(D,)` o 2D `(1, D)`."""
        ...


# ---------------------------------------------------------------------------
# Etapa 1: Chunker con Provenance e Invariante raw[start:end]
# ---------------------------------------------------------------------------


def _extract_markdown_sections(raw: str) -> tuple[list[int], list[str]]:
    """Extrae pares ordenados `(offset, titulo)` de encabezados Markdown fuera de código."""
    offsets: list[int] = []
    titles: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    cursor = 0

    for line in raw.splitlines(keepends=True):
        stripped_line = line.rstrip("\r\n")
        fence_match = _FENCE_RE.match(stripped_line)
        if fence_match is not None:
            marker = fence_match.group(1)
            if fence_char is None:
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                # Only a closing fence with no trailing info string closes the block.
                if not stripped_line[fence_match.end() :].strip():
                    fence_char = None
                    fence_len = 0
        elif fence_char is None:
            heading_match = _HEADING_RE.match(stripped_line)
            if heading_match is not None:
                heading_title = re.sub(r"[ \t]+#+$", "", heading_match.group(2)).strip()
                if heading_title:
                    offsets.append(cursor)
                    titles.append(heading_title)
        cursor += len(line)

    return offsets, titles


def _active_section_at(offsets: Sequence[int], titles: Sequence[str], char_start: int) -> str:
    idx = bisect_right(offsets, char_start) - 1
    return titles[idx] if idx >= 0 else ""


def _choose_chunk_end(raw: str, start: int, hard_end: int) -> int:
    """Elige el punto de corte más semántico dentro de `(start, hard_end]`."""
    n = len(raw)
    if hard_end >= n:
        return n

    min_split = start + max(1, (hard_end - start) // 2)

    para_idx = raw.rfind("\n\n", min_split, hard_end)
    if para_idx != -1 and para_idx > start:
        return para_idx

    last_sentence_end = -1
    for match in _SENTENCE_END_RE.finditer(raw, min_split, min(n, hard_end + 1)):
        if match.end() <= hard_end and match.end() > start:
            last_sentence_end = match.end()
    if last_sentence_end != -1:
        return last_sentence_end

    newline_idx = raw.rfind("\n", min_split, hard_end)
    if newline_idx != -1 and newline_idx > start:
        return newline_idx

    if raw[hard_end].isspace():
        return hard_end

    for pos in range(hard_end - 1, min_split - 1, -1):
        if raw[pos].isspace() and pos > start:
            return pos

    for pos in range(min_split - 1, start, -1):
        if raw[pos].isspace():
            return pos

    return hard_end


def chunk_entry(
    entry: CatalogEntry,
    *,
    chunk_size: int = 400,
    overlap: int = 80,
) -> list[IndexedChunk]:
    """Fragmenta un `CatalogEntry` respetando fronteras seguras y trazabilidad exacta."""
    if not isinstance(entry, CatalogEntry):
        raise TypeError(f"`entry` must be a CatalogEntry, got {type(entry).__name__}.")
    _require_positive_int(chunk_size, "chunk_size")
    _require_non_neg_int(overlap, "overlap")
    if overlap >= chunk_size:
        raise ValueError(f"`overlap` ({overlap}) must be < `chunk_size` ({chunk_size}).")

    raw = entry.content
    n = len(raw)
    if n == 0 or not raw.strip():
        return []

    section_offsets, section_titles = _extract_markdown_sections(raw)
    chunks: list[IndexedChunk] = []
    cursor = 0
    chunk_idx = 0

    while cursor < n:
        start = cursor
        while start < n and raw[start].isspace():
            start += 1
        if start >= n:
            break

        hard_end = min(n, start + chunk_size)
        end = _choose_chunk_end(raw, start, hard_end)

        trimmed_end = end
        while trimmed_end > start and raw[trimmed_end - 1].isspace():
            trimmed_end -= 1

        chunk_text = raw[start:trimmed_end]
        section = _active_section_at(section_offsets, section_titles, start)
        chunks.append(
            IndexedChunk(
                chunk_id=f"{entry.doc_id}#c{chunk_idx}",
                doc_id=entry.doc_id,
                chunk_index=chunk_idx,
                text=chunk_text,
                char_start=start,
                char_end=trimmed_end,
                section=section,
                title=entry.title,
            )
        )
        chunk_idx += 1

        if end >= n or not raw[trimmed_end:].strip():
            break

        if overlap == 0:
            next_cursor = max(end, trimmed_end)
        else:
            raw_back = max(start + 1, trimmed_end - overlap)
            cand = raw_back
            if not raw[raw_back - 1].isspace():
                while cand < trimmed_end and not raw[cand].isspace():
                    cand += 1
            while cand < n and raw[cand].isspace():
                cand += 1

            if start < cand < trimmed_end:
                next_cursor = cand
            elif trimmed_end < end or any(ch.isspace() for ch in raw[start:trimmed_end]):
                next_cursor = max(end, trimmed_end)
            else:
                next_cursor = raw_back

        cursor = max(start + 1, next_cursor)

    return chunks


def chunk_catalog(
    entries: Sequence[CatalogEntry],
    *,
    chunk_size: int = 400,
    overlap: int = 80,
) -> list[IndexedChunk]:
    """Fragmenta un catálogo completo verificando que no existan `doc_id` duplicados."""
    _require_positive_int(chunk_size, "chunk_size")
    _require_non_neg_int(overlap, "overlap")
    if overlap >= chunk_size:
        raise ValueError(f"`overlap` ({overlap}) must be < `chunk_size` ({chunk_size}).")

    seen_doc_ids: set[str] = set()
    all_chunks: list[IndexedChunk] = []
    for entry in entries:
        if not isinstance(entry, CatalogEntry):
            raise TypeError(f"Catalog items must be CatalogEntry, got {type(entry).__name__}.")
        if entry.doc_id in seen_doc_ids:
            raise ValueError(f"Duplicate `doc_id` in catalog: {entry.doc_id!r}.")
        seen_doc_ids.add(entry.doc_id)
        all_chunks.extend(chunk_entry(entry, chunk_size=chunk_size, overlap=overlap))
    return all_chunks


# ---------------------------------------------------------------------------
# Helpers Compartidos de Ranking y Deduplicación
# ---------------------------------------------------------------------------


def _build_search_hits(
    chunks: Sequence[IndexedChunk],
    scores: Sequence[float],
    *,
    retriever: Literal["bm25", "dense"],
    top_k: int,
    min_score: float | None,
    deduplicate: bool,
) -> list[SearchHit]:
    """Ordena candidatos deterministamente, deduplica por `doc_id` opcionalmente y construye hits."""
    if top_k <= 0 or not chunks:
        return []

    scored: list[tuple[float, str, IndexedChunk]] = []
    for chunk, raw_score in zip(chunks, scores, strict=True):
        score_val = float(raw_score)
        if min_score is not None and score_val <= min_score:
            continue
        scored.append((-score_val, chunk.chunk_id, chunk))

    scored.sort(key=lambda item: (item[0], item[1]))

    selected: list[tuple[float, IndexedChunk]] = []
    seen_docs: set[str] = set()
    for neg_score, _, chunk in scored:
        if deduplicate:
            if chunk.doc_id in seen_docs:
                continue
            seen_docs.add(chunk.doc_id)
        selected.append((-neg_score, chunk))
        if len(selected) >= top_k:
            break

    hits: list[SearchHit] = []
    for rank_idx, (score_val, chunk) in enumerate(selected, start=1):
        hits.append(
            SearchHit(
                doc_id=chunk.doc_id,
                chunk_id=chunk.chunk_id,
                score=score_val,
                rank=rank_idx,
                text=chunk.text,
                section=chunk.section,
                title=chunk.title,
                char_start=chunk.char_start,
                char_end=chunk.char_end,
                retriever=retriever,
                bm25_rank=rank_idx if retriever == "bm25" else None,
                dense_rank=rank_idx if retriever == "dense" else None,
            )
        )
    return hits


# ---------------------------------------------------------------------------
# Etapa 2: Índice BM25 Desde Cero
# ---------------------------------------------------------------------------


def tokenize(text: str) -> list[str]:
    """Tokeniza texto en minúsculas preservando identificadores alfanuméricos y `_`."""
    if not isinstance(text, str):
        raise ValueError("`text` must be a string.")
    return _TOKEN_RE.findall(text.lower())


class BM25Index:
    """Índice léxico Okapi BM25 con saturación TF, normalización por longitud e IDF suavizado."""

    def __init__(
        self,
        chunks: Sequence[IndexedChunk],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self._k1 = _require_non_neg_float(k1, "k1")
        self._b = _require_unit_float(b, "b")
        self._chunks: tuple[IndexedChunk, ...] = tuple(chunks)
        for chunk in self._chunks:
            if not isinstance(chunk, IndexedChunk):
                raise TypeError(f"Expected IndexedChunk, got {type(chunk).__name__}.")

        self._n = len(self._chunks)
        self._doc_lengths: list[int] = []
        self._tf: list[Counter[str]] = []
        df_counter: Counter[str] = Counter()

        for chunk in self._chunks:
            tokens = tokenize(chunk.text)
            self._doc_lengths.append(len(tokens))
            counts = Counter(tokens)
            self._tf.append(counts)
            df_counter.update(counts.keys())

        self._df: dict[str, int] = dict(df_counter)
        self._avgdl = (sum(self._doc_lengths) / self._n) if self._n > 0 else 0.0

    def idf(self, term: str) -> float:
        """Retorna el IDF suavizado `ln(1 + (N - df + 0.5) / (df + 0.5))` (> 0)."""
        if not isinstance(term, str):
            raise ValueError("`term` must be a string.")
        if self._n == 0:
            return 0.0
        tokens = tokenize(term)
        if not tokens:
            return 0.0
        key = tokens[0] if len(tokens) == 1 else term.lower().strip()
        df = self._df.get(key, 0)
        return math.log(1.0 + (self._n - df + 0.5) / (df + 0.5))

    def score_all(self, query: str) -> list[float]:
        """Calcula el puntaje BM25 de `query` contra cada chunk indexado en orden."""
        if not isinstance(query, str):
            raise ValueError("`query` must be a string.")
        if self._n == 0 or self._avgdl == 0.0:
            return [0.0] * self._n

        query_tokens = tokenize(query)
        if not query_tokens:
            return [0.0] * self._n

        term_idfs = {
            token: math.log(
                1.0 + (self._n - self._df.get(token, 0) + 0.5) / (self._df.get(token, 0) + 0.5)
            )
            for token in set(query_tokens)
        }

        scores: list[float] = []
        k1 = self._k1
        b = self._b
        avgdl = self._avgdl

        for idx in range(self._n):
            dl = self._doc_lengths[idx]
            if dl == 0:
                scores.append(0.0)
                continue
            tf_map = self._tf[idx]
            norm_factor = k1 * (1.0 - b + b * (dl / avgdl))
            total = 0.0
            for token in query_tokens:
                tf = tf_map.get(token, 0)
                if tf > 0:
                    total += term_idfs[token] * ((tf * (k1 + 1.0)) / (tf + norm_factor))
            scores.append(total)
        return scores

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        deduplicate: bool = True,
    ) -> list[SearchHit]:
        """Retorna los mejores chunks con `score > 0.0` ordenados deterministamente."""
        if not isinstance(query, str):
            raise ValueError("`query` must be a string.")
        if top_k <= 0 or self._n == 0 or not query.strip():
            return []
        scores = self.score_all(query)
        return _build_search_hits(
            self._chunks,
            scores,
            retriever="bm25",
            top_k=top_k,
            min_score=0.0,
            deduplicate=deduplicate,
        )


# ---------------------------------------------------------------------------
# Etapa 3: Índice Denso Vectorizado en NumPy
# ---------------------------------------------------------------------------


def l2_normalize(vectors: NDArray[np.float64]) -> NDArray[np.float64]:
    """Normaliza L2 un vector 1D `(D,)` o matriz 2D `(N, D)` preservando ceros sin NaN."""
    arr = np.asarray(vectors, dtype=np.float64)
    if arr.ndim not in (1, 2):
        raise ValueError(f"Expected 1D or 2D array for normalization, got shape {arr.shape}.")
    if arr.size == 0:
        return arr.copy()
    if not np.all(np.isfinite(arr)):
        raise ValueError("Vectors must contain only finite values (no NaN or inf).")

    if arr.ndim == 1:
        norm = float(np.linalg.norm(arr))
        if norm == 0.0:
            return np.zeros_like(arr, dtype=np.float64)
        return np.asarray(arr / norm, dtype=np.float64)

    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    normalized = np.zeros_like(arr, dtype=np.float64)
    np.divide(arr, norms, out=normalized, where=norms > 0.0)
    return normalized


class DenseVectorIndex:
    """Índice vectorial denso vectorizado en NumPy con similitud coseno segura."""

    def __init__(self, chunks: Sequence[IndexedChunk], embedder: Embedder) -> None:
        self._chunks: tuple[IndexedChunk, ...] = tuple(chunks)
        for chunk in self._chunks:
            if not isinstance(chunk, IndexedChunk):
                raise TypeError(f"Expected IndexedChunk, got {type(chunk).__name__}.")
        self._embedder = embedder

        if not self._chunks:
            self._dim = 0
            self._matrix: NDArray[np.float64] = np.zeros((0, 0), dtype=np.float64)
            return

        raw_matrix = np.asarray(
            embedder.embed_texts([chunk.text for chunk in self._chunks]),
            dtype=np.float64,
        )
        if raw_matrix.ndim != 2 or raw_matrix.shape[0] != len(self._chunks) or raw_matrix.shape[1] == 0:
            raise ValueError(
                f"Expected embed_texts shape ({len(self._chunks)}, D) with D > 0, got {raw_matrix.shape}."
            )
        self._dim = int(raw_matrix.shape[1])
        self._matrix = l2_normalize(raw_matrix)

    def score_all(self, query: str) -> NDArray[np.float64]:
        """Calcula la similitud coseno vectorizada entre `query` y todos los chunks."""
        if not isinstance(query, str):
            raise ValueError("`query` must be a string.")
        if not self._chunks:
            return np.zeros((0,), dtype=np.float64)

        raw_query = np.asarray(self._embedder.embed_query(query), dtype=np.float64)
        if raw_query.ndim == 2 and raw_query.shape == (1, self._dim):
            q_vec = raw_query[0]
        elif raw_query.ndim == 1 and raw_query.shape == (self._dim,):
            q_vec = raw_query
        else:
            raise ValueError(
                f"Expected embed_query shape ({self._dim},) or (1, {self._dim}), got {raw_query.shape}."
            )

        q_norm = l2_normalize(q_vec)
        scores = np.clip(self._matrix @ q_norm, -1.0, 1.0)
        return np.asarray(scores, dtype=np.float64)

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        deduplicate: bool = True,
    ) -> list[SearchHit]:
        """Retorna los `top_k` chunks más cercanos por similitud coseno sin NaNs."""
        if not isinstance(query, str):
            raise ValueError("`query` must be a string.")
        if top_k <= 0 or not self._chunks or not query.strip():
            return []
        scores = self.score_all(query)
        return _build_search_hits(
            self._chunks,
            [float(s) for s in scores],
            retriever="dense",
            top_k=top_k,
            min_score=None,
            deduplicate=deduplicate,
        )


# ---------------------------------------------------------------------------
# Etapa 4: Fusión Híbrida RRF + Deduplicación + Hot-Swapping
# ---------------------------------------------------------------------------


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[SearchHit]],
    *,
    k: int = 60,
    top_k: int | None = None,
    deduplicate: bool = True,
) -> list[SearchHit]:
    """Fusiona múltiples rankings usando Reciprocal Rank Fusion (`1 / (k + rank)`)."""
    _require_positive_int(k, "k")
    if top_k is not None:
        if isinstance(top_k, bool) or not isinstance(top_k, int):
            raise ValueError(f"`top_k` must be an integer or None, got {top_k!r}.")
        if top_k <= 0:
            return []

    rrf_scores: dict[str, float] = {}
    best_rep: dict[str, tuple[tuple[int, int], SearchHit]] = {}
    bm25_ranks: dict[str, int] = {}
    dense_ranks: dict[str, int] = {}

    for list_idx, ranking in enumerate(rankings):
        ordered = sorted(ranking, key=lambda h: h.rank)
        seen_in_list: set[str] = set()
        effective_rank = 0

        for hit in ordered:
            key = hit.doc_id if deduplicate else hit.chunk_id
            if key in seen_in_list:
                continue
            seen_in_list.add(key)
            effective_rank += 1

            rrf_scores[key] = rrf_scores.get(key, 0.0) + 1.0 / (k + effective_rank)

            priority = (effective_rank, list_idx)
            if key not in best_rep or priority < best_rep[key][0]:
                best_rep[key] = (priority, hit)

            if hit.retriever == "bm25":
                prev_bm25 = bm25_ranks.get(key)
                bm25_ranks[key] = effective_rank if prev_bm25 is None else min(prev_bm25, effective_rank)
            elif hit.retriever == "dense":
                prev_dense = dense_ranks.get(key)
                dense_ranks[key] = (
                    effective_rank if prev_dense is None else min(prev_dense, effective_rank)
                )

    sorted_keys = sorted(
        rrf_scores.keys(),
        key=lambda key: (-rrf_scores[key], best_rep[key][1].doc_id, best_rep[key][1].chunk_id),
    )
    if top_k is not None:
        sorted_keys = sorted_keys[:top_k]

    fused_hits: list[SearchHit] = []
    for rank_idx, key in enumerate(sorted_keys, start=1):
        rep = best_rep[key][1]
        fused_hits.append(
            SearchHit(
                doc_id=rep.doc_id,
                chunk_id=rep.chunk_id,
                score=rrf_scores[key],
                rank=rank_idx,
                text=rep.text,
                section=rep.section,
                title=rep.title,
                char_start=rep.char_start,
                char_end=rep.char_end,
                retriever="hybrid",
                bm25_rank=bm25_ranks.get(key),
                dense_rank=dense_ranks.get(key),
            )
        )
    return fused_hits


@dataclass(frozen=True, slots=True)
class _CatalogSnapshot:
    version: str
    entries: tuple[CatalogEntry, ...]
    chunks: tuple[IndexedChunk, ...]
    bm25_index: BM25Index
    dense_index: DenseVectorIndex


class HybridCatalogSearch:
    """Motor híbrido BM25 + Denso (RRF) con *hot-swapping* atómico y benchmark científico."""

    def __init__(
        self,
        embedder: Embedder,
        *,
        entries: Sequence[CatalogEntry] = (),
        chunk_size: int = 400,
        overlap: int = 80,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
        rrf_k: int = 60,
        index_version: str = "v1",
    ) -> None:
        _require_positive_int(chunk_size, "chunk_size")
        _require_non_neg_int(overlap, "overlap")
        if overlap >= chunk_size:
            raise ValueError(f"`overlap` ({overlap}) must be < `chunk_size` ({chunk_size}).")
        _require_non_neg_float(bm25_k1, "bm25_k1")
        _require_unit_float(bm25_b, "bm25_b")
        _require_positive_int(rrf_k, "rrf_k")
        if not isinstance(index_version, str) or not index_version.strip():
            raise ValueError("`index_version` must be a non-empty string.")

        self._embedder = embedder
        self._chunk_size = chunk_size
        self._overlap = overlap
        self._bm25_k1 = float(bm25_k1)
        self._bm25_b = float(bm25_b)
        self._rrf_k = rrf_k
        self._lock = threading.RLock()
        self._swap_count = 0
        self._snapshot = self._build_snapshot(entries, version=index_version)

    def _build_snapshot(
        self,
        entries: Sequence[CatalogEntry],
        *,
        version: str,
    ) -> _CatalogSnapshot:
        entry_tuple = tuple(entries)
        chunks = tuple(
            chunk_catalog(entry_tuple, chunk_size=self._chunk_size, overlap=self._overlap)
        )
        bm25_index = BM25Index(chunks, k1=self._bm25_k1, b=self._bm25_b)
        dense_index = DenseVectorIndex(chunks, self._embedder)
        return _CatalogSnapshot(
            version=version,
            entries=entry_tuple,
            chunks=chunks,
            bm25_index=bm25_index,
            dense_index=dense_index,
        )

    @property
    def index_version(self) -> str:
        """Etiqueta de versión del snapshot de índice actualmente activo."""
        with self._lock:
            return self._snapshot.version

    @property
    def swap_count(self) -> int:
        """Número de reemplazos (*hot-swaps*) completados tras la inicialización."""
        with self._lock:
            return self._swap_count

    @property
    def chunks(self) -> tuple[IndexedChunk, ...]:
        """Instantánea inmutable de los chunks actualmente indexados."""
        with self._lock:
            return self._snapshot.chunks

    @property
    def num_docs(self) -> int:
        """Cantidad de `CatalogEntry` en el snapshot activo."""
        with self._lock:
            return len(self._snapshot.entries)

    @property
    def num_chunks(self) -> int:
        """Cantidad de `IndexedChunk` en el snapshot activo."""
        with self._lock:
            return len(self._snapshot.chunks)

    def swap_index(
        self,
        entries: Sequence[CatalogEntry],
        *,
        version: str | None = None,
    ) -> str:
        """Construye un nuevo índice completo y reemplaza el snapshot activo atómicamente."""
        if version is not None and (not isinstance(version, str) or not version.strip()):
            raise ValueError("`version` must be None or a non-empty string.")

        with self._lock:
            resolved_version = (
                version if version is not None else f"v{self._swap_count + 2}"
            )
            # Build & validate the entire new snapshot before touching self._snapshot.
            new_snapshot = self._build_snapshot(entries, version=resolved_version)
            self._snapshot = new_snapshot
            self._swap_count += 1
            return resolved_version

    def search_bm25(
        self,
        query: str,
        *,
        top_k: int = 5,
        deduplicate: bool = True,
    ) -> list[SearchHit]:
        """Ejecuta búsqueda puramente léxica sobre el índice BM25 activo."""
        with self._lock:
            snap = self._snapshot
        return snap.bm25_index.search(query, top_k=top_k, deduplicate=deduplicate)

    def search_dense(
        self,
        query: str,
        *,
        top_k: int = 5,
        deduplicate: bool = True,
    ) -> list[SearchHit]:
        """Ejecuta búsqueda puramente semántica sobre el índice vectorial activo."""
        with self._lock:
            snap = self._snapshot
        return snap.dense_index.search(query, top_k=top_k, deduplicate=deduplicate)

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        rrf_k: int | None = None,
        candidate_k: int | None = None,
    ) -> list[SearchHit]:
        """Ejecuta búsqueda híbrida combinando BM25 y Denso mediante RRF deduplicado por `doc_id`."""
        if not isinstance(query, str):
            raise ValueError("`query` must be a string.")
        effective_rrf_k = self._rrf_k if rrf_k is None else rrf_k
        _require_positive_int(effective_rrf_k, "rrf_k")
        if candidate_k is not None:
            _require_positive_int(candidate_k, "candidate_k")
        if top_k <= 0 or not query.strip():
            return []

        with self._lock:
            snap = self._snapshot

        if not snap.chunks:
            return []

        pool_k = len(snap.entries) if candidate_k is None else candidate_k
        bm25_hits = snap.bm25_index.search(query, top_k=pool_k, deduplicate=True)
        dense_hits = snap.dense_index.search(query, top_k=pool_k, deduplicate=True)
        return reciprocal_rank_fusion(
            [bm25_hits, dense_hits],
            k=effective_rrf_k,
            top_k=top_k,
            deduplicate=True,
        )

    def evaluate(
        self,
        eval_cases: Sequence[tuple[str, AbstractSet[str]]],
        *,
        k: int = 5,
        mode: Literal["hybrid", "bm25", "dense"] = "hybrid",
    ) -> EvalMetrics:
        """Evalúa el modo indicado (`bm25`, `dense` o `hybrid`) con `Recall@k` y `MRR`."""
        if mode not in VALID_RETRIEVERS:
            raise ValueError(
                f"Invalid evaluation mode {mode!r}; expected one of {sorted(VALID_RETRIEVERS)}."
            )
        search_fns: dict[str, Callable[[str, int], Sequence[SearchHit]]] = {
            "hybrid": lambda q, limit: self.search(q, top_k=limit),
            "bm25": lambda q, limit: self.search_bm25(q, top_k=limit, deduplicate=True),
            "dense": lambda q, limit: self.search_dense(q, top_k=limit, deduplicate=True),
        }
        return evaluate_retrieval(eval_cases, search_fns[mode], k=k)

    def benchmark(
        self,
        eval_cases: Sequence[tuple[str, AbstractSet[str]]],
        *,
        k: int = 5,
    ) -> dict[str, EvalMetrics]:
        """Compara `bm25`, `dense` y `hybrid` sobre el mismo conjunto de evaluación."""
        return {
            "bm25": self.evaluate(eval_cases, k=k, mode="bm25"),
            "dense": self.evaluate(eval_cases, k=k, mode="dense"),
            "hybrid": self.evaluate(eval_cases, k=k, mode="hybrid"),
        }


# ---------------------------------------------------------------------------
# Etapa 5: Funciones Puras de Métricas Recall@k y MRR
# ---------------------------------------------------------------------------


def deduplicate_doc_ids(doc_ids: Iterable[str]) -> list[str]:
    """Deduplica identificadores de documento preservando su orden de aparición."""
    seen: set[str] = set()
    unique: list[str] = []
    for doc_id in doc_ids:
        if doc_id not in seen:
            seen.add(doc_id)
            unique.append(doc_id)
    return unique


def compute_recall_at_k(
    retrieved_doc_ids: Sequence[str],
    relevant_doc_ids: AbstractSet[str],
    k: int,
) -> float:
    """Calcula `Recall@k` deduplicando `retrieved_doc_ids` antes de cortar `[:k]`."""
    if k <= 0 or not relevant_doc_ids:
        return 0.0
    top_k_unique = deduplicate_doc_ids(retrieved_doc_ids)[:k]
    hits = sum(1 for doc_id in top_k_unique if doc_id in relevant_doc_ids)
    return hits / len(relevant_doc_ids)


def compute_reciprocal_rank(
    retrieved_doc_ids: Sequence[str],
    relevant_doc_ids: AbstractSet[str],
    k: int,
) -> float:
    """Calcula `Reciprocal Rank @ k` usando únicamente la primera posición relevante."""
    if k <= 0 or not relevant_doc_ids:
        return 0.0
    top_k_unique = deduplicate_doc_ids(retrieved_doc_ids)[:k]
    for rank_idx, doc_id in enumerate(top_k_unique, start=1):
        if doc_id in relevant_doc_ids:
            return 1.0 / rank_idx
    return 0.0


def evaluate_retrieval(
    eval_cases: Sequence[tuple[str, AbstractSet[str]]],
    search_fn: Callable[[str, int], Sequence[SearchHit]],
    *,
    k: int = 5,
) -> EvalMetrics:
    """Evalúa `search_fn(query, k)` promediando `Recall@k` y `MRR` sobre qrels válidos."""
    _require_positive_int(k, "k")

    recalls: list[float] = []
    rrs: list[float] = []
    skipped = 0

    for query, relevant_doc_ids in eval_cases:
        if not relevant_doc_ids:
            skipped += 1
            continue
        hits = search_fn(query, k)
        retrieved_ids = [hit.doc_id for hit in hits]
        recalls.append(compute_recall_at_k(retrieved_ids, relevant_doc_ids, k))
        rrs.append(compute_reciprocal_rank(retrieved_ids, relevant_doc_ids, k))

    num_valid = len(recalls)
    if num_valid == 0:
        return EvalMetrics(
            recall_at_k=0.0,
            mrr=0.0,
            k=k,
            num_queries=0,
            skipped_queries=skipped,
        )

    return EvalMetrics(
        recall_at_k=min(1.0, sum(recalls) / num_valid),
        mrr=min(1.0, sum(rrs) / num_valid),
        k=k,
        num_queries=num_valid,
        skipped_queries=skipped,
    )
