"""#75: Rewrite the Query Before You Search (ps_075_rewrite_query_before_search).

Semana: week_04_advanced_retrieval
Modo: implement | Stack: live | Dificultad: medium

Implementa las funciones públicas respetando firmas y type hints.
Ejecuta:
    uv run pytest week_04_advanced_retrieval/ps_075_rewrite_query_before_search/test_solution.py -v -m "not live"
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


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
    """Extrae códigos técnicos (`ERR_4092`, `HTTP-429`, `v2.1`, símbolos snake/UPPER)."""
    raise NotImplementedError("TODO: Implementa extract_protected_identifiers en starter.py")


def rewrite_query_plan(
    query: str,
    history: Sequence[tuple[str, str]],
    rewriter: QueryRewriterProtocol,
    *,
    max_variants: int = 4,
) -> RewrittenQueryPlan:
    """Construye un `RewrittenQueryPlan` deduplicado preservando identificadores críticos."""
    raise NotImplementedError("TODO: Implementa rewrite_query_plan en starter.py")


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
    raise NotImplementedError("TODO: Implementa search_with_rewrites en starter.py")
