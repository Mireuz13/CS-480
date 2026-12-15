"""Solución de referencia para #72: Search by Meaning, Not by Words."""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray

SearchMode = Literal["lexical", "semantic", "hybrid"]
_TOKEN_RE = re.compile(r"[a-z0-9_]+")


@dataclass(frozen=True, slots=True)
class CorpusDocument:
    """Documento del corpus técnico indexado."""

    doc_id: str
    title: str
    content: str


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Resultado rankeado devuelto por un recuperador léxico, semántico o híbrido."""

    doc_id: str
    score: float
    rank: int
    mode: SearchMode


@runtime_checkable
class EmbedderProtocol(Protocol):
    """Protocolo de embedder inyectable para pruebas offline y modelos reales."""

    def embed_documents(self, texts: Sequence[str]) -> NDArray[np.float64]:
        """Retorna matriz 2D `(N, D)` con un vector por documento."""
        ...

    def embed_query(self, query: str) -> NDArray[np.float64]:
        """Retorna vector 1D `(D,)` para la consulta."""
        ...


def _validate_top_k(top_k: int) -> int:
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0:
        raise ValueError(f"`top_k` must be a non-negative integer, got {top_k!r}.")
    return top_k


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def lexical_search(
    query: str,
    docs: Sequence[CorpusDocument],
    *,
    top_k: int = 5,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[SearchResult]:
    """Recupera los `top_k` documentos usando BM25 léxico sobre `title + content`."""
    if not isinstance(query, str):
        raise TypeError("`query` must be a str.")
    limit = _validate_top_k(top_k)
    if limit == 0 or not docs:
        return []

    query_tokens = _tokenize(query)
    if not query_tokens:
        return []

    doc_tokens_list = [_tokenize(f"{doc.title} {doc.content}") for doc in docs]
    n_docs = len(docs)
    avgdl = sum(len(toks) for toks in doc_tokens_list) / n_docs
    df_counts: Counter[str] = Counter()
    tf_maps: list[Counter[str]] = []
    for toks in doc_tokens_list:
        tf_map = Counter(toks)
        tf_maps.append(tf_map)
        for term in tf_map:
            df_counts[term] += 1

    scored: list[tuple[float, str]] = []
    for doc, toks, tf_map in zip(docs, doc_tokens_list, tf_maps, strict=True):
        dl = len(toks)
        score = 0.0
        for term in query_tokens:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            df = df_counts[term]
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = tf + k1 * (1.0 - b + b * (dl / max(avgdl, 1e-9)))
            score += idf * ((tf * (k1 + 1.0)) / denom)
        if score > 0.0:
            scored.append((score, doc.doc_id))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [
        SearchResult(doc_id=doc_id, score=score, rank=idx, mode="lexical")
        for idx, (score, doc_id) in enumerate(scored[:limit], start=1)
    ]


def semantic_search(
    query: str,
    docs: Sequence[CorpusDocument],
    embedder: EmbedderProtocol,
    *,
    top_k: int = 5,
) -> list[SearchResult]:
    """Recupera los `top_k` documentos usando similitud coseno vectorizada en NumPy."""
    if not isinstance(query, str):
        raise TypeError("`query` must be a str.")
    limit = _validate_top_k(top_k)
    if limit == 0 or not docs or not query.strip():
        return []

    doc_texts = [f"{doc.title}\n{doc.content}" for doc in docs]
    doc_mat = np.asarray(embedder.embed_documents(doc_texts), dtype=np.float64)
    q_vec = np.asarray(embedder.embed_query(query), dtype=np.float64).reshape(-1)
    if doc_mat.ndim != 2 or doc_mat.shape[0] != len(docs):
        raise ValueError("`embed_documents` returned incompatible shape.")
    if q_vec.shape[0] != doc_mat.shape[1]:
        raise ValueError("Query embedding dimension does not match document embeddings.")

    q_norm = float(np.linalg.norm(q_vec))
    if q_norm == 0.0 or not math.isfinite(q_norm):
        return [
            SearchResult(doc_id=doc.doc_id, score=0.0, rank=idx, mode="semantic")
            for idx, doc in enumerate(sorted(docs, key=lambda d: d.doc_id)[:limit], start=1)
        ]

    doc_norms = np.linalg.norm(doc_mat, axis=1)
    dots = doc_mat @ q_vec
    sims = np.zeros(len(docs), dtype=np.float64)
    np.divide(dots, doc_norms * q_norm, out=sims, where=doc_norms > 0.0)

    scored = [(float(sims[i]), docs[i].doc_id) for i in range(len(docs))]
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [
        SearchResult(doc_id=doc_id, score=score, rank=idx, mode="semantic")
        for idx, (score, doc_id) in enumerate(scored[:limit], start=1)
    ]


def hybrid_search(
    query: str,
    docs: Sequence[CorpusDocument],
    embedder: EmbedderProtocol,
    *,
    top_k: int = 5,
    rrf_k: int = 60,
) -> list[SearchResult]:
    """Combina `lexical_search` y `semantic_search` mediante Reciprocal Rank Fusion."""
    limit = _validate_top_k(top_k)
    if isinstance(rrf_k, bool) or not isinstance(rrf_k, int) or rrf_k <= 0:
        raise ValueError(f"`rrf_k` must be a positive integer, got {rrf_k!r}.")
    if limit == 0 or not docs:
        return []

    pool_k = len(docs)
    lex_hits = lexical_search(query, docs, top_k=pool_k)
    sem_hits = semantic_search(query, docs, embedder, top_k=pool_k)

    fused: dict[str, float] = {}
    for hits in (lex_hits, sem_hits):
        for hit in hits:
            fused[hit.doc_id] = fused.get(hit.doc_id, 0.0) + (1.0 / (rrf_k + hit.rank))

    ordered = sorted(fused.items(), key=lambda item: (-item[1], item[0]))
    return [
        SearchResult(doc_id=doc_id, score=score, rank=idx, mode="hybrid")
        for idx, (doc_id, score) in enumerate(ordered[:limit], start=1)
    ]


def compare_lexical_vs_semantic(
    query: str,
    docs: Sequence[CorpusDocument],
    embedder: EmbedderProtocol,
    *,
    top_k: int = 3,
) -> dict[str, list[str]]:
    """Retorna los `doc_id` top-k bajo `'lexical'`, `'semantic'` y `'hybrid'`."""
    return {
        "lexical": [r.doc_id for r in lexical_search(query, docs, top_k=top_k)],
        "semantic": [r.doc_id for r in semantic_search(query, docs, embedder, top_k=top_k)],
        "hybrid": [r.doc_id for r in hybrid_search(query, docs, embedder, top_k=top_k)],
    }
