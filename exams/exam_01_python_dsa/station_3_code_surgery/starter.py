"""Estación 3 — Cirugía de código (exam_01_python_dsa).

Repara `merge_overlapping_spans` para cumplir todo el contrato y pasar:
    uv run pytest exams/exam_01_python_dsa/station_3_code_surgery/test_surgery.py -v
"""
from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TextSpan:
    """Fragmento recuperado de un documento dentro de una ventana semiabierta [start, end)."""

    doc_id: str
    start: int
    end: int
    score: float

    def __post_init__(self) -> None:
        if not self.doc_id:
            raise ValueError("doc_id must be a non-empty string.")
        if self.start < 0 or self.end <= self.start:
            raise ValueError(
                f"Invalid span bounds [{self.start}, {self.end}); require 0 <= start < end."
            )
        if not math.isfinite(self.score):
            raise ValueError(f"score must be finite, got {self.score!r}.")


def merge_overlapping_spans(spans: Iterable[TextSpan]) -> list[TextSpan]:
    """Compacta spans solapados o contiguos por documento y los ordena por relevancia.

    TODO (Cirugía de 15 min):
    Esta versión heredada falla silenciosamente cuando hay múltiples documentos
    intercalados, spans contiguos (`next.start == prev.end`), spans anidados,
    scores decrecientes o requerimientos de orden final `(-score, doc_id, start, end)`.
    """
    ordered = sorted(spans, key=lambda span: (span.start, span.end))
    if not ordered:
        return []

    merged: list[TextSpan] = [ordered[0]]
    for span in ordered[1:]:
        last = merged[-1]
        if span.doc_id == last.doc_id and span.start < last.end:
            merged[-1] = TextSpan(
                doc_id=last.doc_id,
                start=last.start,
                end=span.end,
                score=span.score,
            )
        else:
            merged.append(span)

    return merged
