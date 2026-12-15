"""#76: Filter by Metadata Before You Rank (ps_076_metadata_pre_filtering).

Semana: week_04_advanced_retrieval
Modo: implement | Stack: live | Dificultad: medium

Implementa las funciones públicas respetando firmas y type hints.
Ejecuta:
    uv run pytest week_04_advanced_retrieval/ps_076_metadata_pre_filtering/test_solution.py -v -m "not live"
"""
from __future__ import annotations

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


def matches_filter(record: MetadataRecord, flt: MetadataFilter) -> bool:
    """Evalúa si `record` cumple todas las condiciones activas de `flt`."""
    raise NotImplementedError("TODO: Implementa matches_filter en starter.py")


def prefilter_and_rank(
    query_vec: Sequence[float] | NDArray[np.float64],
    records: Sequence[MetadataRecord],
    flt: MetadataFilter,
    *,
    top_k: int = 5,
) -> list[tuple[str, float]]:
    """Filtra primero por metadatos y luego rankea los candidatos elegibles por coseno."""
    raise NotImplementedError("TODO: Implementa prefilter_and_rank en starter.py")


def naive_postfilter_and_rank(
    query_vec: Sequence[float] | NDArray[np.float64],
    records: Sequence[MetadataRecord],
    flt: MetadataFilter,
    *,
    top_k: int = 5,
) -> list[tuple[str, float]]:
    """Rankea globalmente Top-K y filtra después (implementación de contraste pedagógico)."""
    raise NotImplementedError("TODO: Implementa naive_postfilter_and_rank en starter.py")
