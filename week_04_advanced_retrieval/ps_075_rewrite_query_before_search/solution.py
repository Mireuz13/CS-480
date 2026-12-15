"""Solución de referencia para #75: Rewrite the Query Before You Search."""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

_IDENT_RE = re.compile(
    r"\b(?:[A-Z][A-Z0-9]*(?:[-_][A-Z0-9]+)+|[A-Z]{2,}[0-9]+|v?\d+\.\d+(?:\.\d+)?)\b"
)


@dataclass(frozen=True, slots=True)
class RewrittenQueryPlan:
    """Plan estructurado de reescritura de consulta antes del retrieval."""

    original_query: str
    standalone_query: str
    variants: tuple[str, ...]
    preserved_identifiers: tuple[str, ...]


@runtime_checkable
class QueryRewriterProtocol(Protocol):
    """Protocolo de reescritor LLM (inyectable con mock offline o cliente real)."""

    def rewrite(
        self,
        query: str,
        history: Sequence[tuple[str, str]],
    ) -> Sequence[str]:
        """Genera una o más consultas reescritas autocontenidas."""
        ...


def extract_protected_identifiers(text: str) -> list[str]:
    """Extrae identificadores técnicos literales preservando el orden de aparición."""
    if not isinstance(text, str):
        raise TypeError("`text` must be a str.")
    seen: set[str] = set()
    ordered: list[str] = []
    for match in _IDENT_RE.finditer(text):
        token = match.group(0)
        if token not in seen:
            seen.add(token)
            ordered.append(token)
    return ordered


def _ensure_identifiers(candidate: str, protected: Sequence[str]) -> str:
    missing = [ident for ident in protected if ident not in candidate]
    if not missing:
        return candidate
    return f"{candidate} {' '.join(missing)}".strip()


def rewrite_query_plan(
    query: str,
    history: Sequence[tuple[str, str]],
    rewriter: QueryRewriterProtocol,
    *,
    max_variants: int = 4,
) -> RewrittenQueryPlan:
    """Construye un `RewrittenQueryPlan` deduplicado preservando identificadores críticos."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("`query` must be a non-empty string.")
    if isinstance(max_variants, bool) or not isinstance(max_variants, int) or max_variants <= 0:
        raise ValueError(f"`max_variants` must be a positive integer, got {max_variants!r}.")

    cleaned_original = " ".join(query.split())
    protected = extract_protected_identifiers(cleaned_original)

    raw_candidates = list(rewriter.rewrite(cleaned_original, history))
    deduped: list[str] = []
    seen_norm: set[str] = set()

    for cand in raw_candidates:
        if not isinstance(cand, str):
            continue
        normalized = " ".join(cand.split())
        if not normalized:
            continue
        repaired = _ensure_identifiers(normalized, protected)
        key = repaired.casefold()
        if key not in seen_norm:
            seen_norm.add(key)
            deduped.append(repaired)
        if len(deduped) >= max_variants:
            break

    if not deduped:
        deduped.append(cleaned_original)
        seen_norm.add(cleaned_original.casefold())

    standalone = deduped[0]
    if cleaned_original.casefold() not in seen_norm and len(deduped) < max_variants:
        deduped.append(cleaned_original)

    return RewrittenQueryPlan(
        original_query=cleaned_original,
        standalone_query=standalone,
        variants=tuple(deduped),
        preserved_identifiers=tuple(protected),
    )


def search_with_rewrites(
    query: str,
    history: Sequence[tuple[str, str]],
    rewriter: QueryRewriterProtocol,
    search_fn: Callable[[str], Sequence[str]],
    *,
    top_k: int = 5,
    rrf_k: int = 60,
) -> list[tuple[str, float]]:
    """Ejecuta `search_fn` sobre cada variante y fusiona resultados vía RRF."""
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0:
        raise ValueError(f"`top_k` must be a non-negative integer, got {top_k!r}.")
    if isinstance(rrf_k, bool) or not isinstance(rrf_k, int) or rrf_k <= 0:
        raise ValueError(f"`rrf_k` must be a positive integer, got {rrf_k!r}.")

    plan = rewrite_query_plan(query, history, rewriter)
    if top_k == 0:
        return []

    scores: dict[str, float] = {}
    for variant in plan.variants:
        seen_in_variant: set[str] = set()
        for rank, doc_id in enumerate(search_fn(variant), start=1):
            if doc_id in seen_in_variant:
                continue
            seen_in_variant.add(doc_id)
            scores[doc_id] = scores.get(doc_id, 0.0) + (1.0 / (rrf_k + rank))

    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return ordered[:top_k]
