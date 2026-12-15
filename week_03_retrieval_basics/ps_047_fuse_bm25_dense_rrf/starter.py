"""#47: Fuse BM25 and Dense Search With RRF (ps_047_fuse_bm25_dense_rrf).

Semana: week_03_retrieval_basics
Modo: implement | Stack: stdlib | Dificultad: medium

Implementa las funciones públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_03_retrieval_basics/ps_047_fuse_bm25_dense_rrf/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FusedResult:
    """Resultado fusionado mediante Reciprocal Rank Fusion."""

    doc_id: str
    rrf_score: float
    rank: int
    list_ranks: tuple[int | None, ...]


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]],
    *,
    k: int = 60,
    weights: Sequence[float] | None = None,
    top_k: int | None = None,
) -> list[FusedResult]:
    """Fusiona 1+ listas rankeadas con `score(d) = sum(weight / (k + rank))` (1-based).

    Reglas:
    - Cada lista en `rankings` se deduplica preservando el primer puesto de cada `doc_id`.
    - Documentos presentes en un subconjunto de listas conservan sus contribuciones y
      muestran `None` en `list_ranks` para las listas donde estuvieron ausentes.
    - Ordena descendentemente por `rrf_score` con desempate determinista por `doc_id` ascendente.
    - Si `top_k == 0` o todas las listas están vacías, retorna `[]`.

    Raises:
        ValueError: Si `rankings` está vacío, `k <= 0`, `top_k < 0`, `doc_id` inválido,
            o `weights` tiene longitud distinta / valores negativos o no finitos.
    """
    raise NotImplementedError("TODO: Implementa reciprocal_rank_fusion en starter.py")


def fuse_bm25_and_dense(
    bm25_results: Sequence[tuple[str, float]],
    dense_results: Sequence[tuple[str, float]],
    *,
    k: int = 60,
    bm25_weight: float = 1.0,
    dense_weight: float = 1.0,
    top_k: int | None = None,
) -> list[FusedResult]:
    """Ordena resultados `(doc_id, score)` de BM25 y Denso y los fusiona con RRF."""
    raise NotImplementedError("TODO: Implementa fuse_bm25_and_dense en starter.py")


def naive_raw_sum_fusion(
    bm25_scores: Sequence[tuple[str, float]],
    dense_scores: Sequence[tuple[str, float]],
    *,
    top_k: int | None = None,
) -> list[tuple[str, float]]:
    """Baseline ingenuo (`bm25 + cosine`) para analizar fallos por escalas sin calibrar."""
    raise NotImplementedError("TODO: Implementa naive_raw_sum_fusion en starter.py")
