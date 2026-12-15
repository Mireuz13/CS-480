"""Solución de referencia para #76: Filter by Metadata Before You Rank."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class MetadataRecord:
    """Documento vectorizado acompañado de metadatos de acceso y dominio."""

    doc_id: str
    tenant_id: str
    year: int
    tags: tuple[str, ...]
    access_level: str
    vector: NDArray[np.float64]
    text: str = ""


@dataclass(frozen=True, slots=True)
class MetadataFilter:
    """Restricciones estructuradas a evaluar ANTES de rankear similitudes."""

    tenant_id: str | None = None
    min_year: int | None = None
    max_year: int | None = None
    required_tags: tuple[str, ...] = ()
    allowed_access_levels: frozenset[str] | None = None

    def __post_init__(self) -> None:
        if (
            self.min_year is not None
            and self.max_year is not None
            and self.min_year > self.max_year
        ):
            raise ValueError(
                f"`min_year` ({self.min_year}) cannot exceed `max_year` ({self.max_year})."
            )


def matches_filter(record: MetadataRecord, flt: MetadataFilter) -> bool:
    """Evalúa si `record` cumple todas las condiciones activas de `flt`."""
    if flt.tenant_id is not None and record.tenant_id != flt.tenant_id:
        return False
    if flt.min_year is not None and record.year < flt.min_year:
        return False
    if flt.max_year is not None and record.year > flt.max_year:
        return False
    if flt.allowed_access_levels is not None and record.access_level not in flt.allowed_access_levels:
        return False
    if flt.required_tags:
        record_tags = {t.strip().lower() for t in record.tags}
        needed = {t.strip().lower() for t in flt.required_tags if t.strip()}
        if not needed.issubset(record_tags):
            return False
    return True


def _cosine_rank(
    query_vec: Sequence[float] | NDArray[np.float64],
    candidates: Sequence[MetadataRecord],
    top_k: int,
) -> list[tuple[str, float]]:
    if not candidates or top_k == 0:
        return []
    q = np.asarray(query_vec, dtype=np.float64).reshape(-1)
    if q.size == 0 or not np.all(np.isfinite(q)):
        raise ValueError("`query_vec` must be a non-empty finite vector.")
    mat = np.vstack([np.asarray(c.vector, dtype=np.float64).reshape(-1) for c in candidates])
    if mat.shape[1] != q.shape[0]:
        raise ValueError("Dimension mismatch between `query_vec` and candidate vectors.")

    q_norm = float(np.linalg.norm(q))
    if q_norm == 0.0 or not math.isfinite(q_norm):
        return [(c.doc_id, 0.0) for c in sorted(candidates, key=lambda x: x.doc_id)[:top_k]]

    norms = np.linalg.norm(mat, axis=1)
    sims = np.zeros(len(candidates), dtype=np.float64)
    np.divide(mat @ q, norms * q_norm, out=sims, where=norms > 0.0)
    scored = [(candidates[i].doc_id, float(sims[i])) for i in range(len(candidates))]
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored[:top_k]


def prefilter_and_rank(
    query_vec: Sequence[float] | NDArray[np.float64],
    records: Sequence[MetadataRecord],
    flt: MetadataFilter,
    *,
    top_k: int = 5,
) -> list[tuple[str, float]]:
    """Filtra primero por metadatos y luego rankea los candidatos elegibles por coseno."""
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0:
        raise ValueError(f"`top_k` must be a non-negative integer, got {top_k!r}.")
    if top_k == 0 or not records:
        return []

    eligible = [rec for rec in records if matches_filter(rec, flt)]
    return _cosine_rank(query_vec, eligible, top_k)


def naive_postfilter_and_rank(
    query_vec: Sequence[float] | NDArray[np.float64],
    records: Sequence[MetadataRecord],
    flt: MetadataFilter,
    *,
    top_k: int = 5,
) -> list[tuple[str, float]]:
    """Rankea globalmente Top-K y filtra después (demostración del fallo de post-filtering)."""
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 0:
        raise ValueError(f"`top_k` must be a non-negative integer, got {top_k!r}.")
    if top_k == 0 or not records:
        return []

    by_id = {rec.doc_id: rec for rec in records}
    global_top = _cosine_rank(query_vec, records, top_k)
    return [(doc_id, score) for doc_id, score in global_top if matches_filter(by_id[doc_id], flt)]
