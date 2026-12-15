"""#70: Put the Answer Where the Model Will Read It (ps_070_position_context_lost_in_middle).

Semana: week_02_context_engineering
Modo: implement | Stack: live | Dificultad: medium

Implementa el reordenamiento anti-U-curve (Paper 01: Lost in the Middle, Liu et al. 2023),
truncamiento top-k, evaluación de curva en U y lector QA HTTP respetando firmas y type hints.
Ejecuta:
    uv run pytest week_02_context_engineering/ps_070_position_context_lost_in_middle/test_solution.py -v -m "not live"
"""
from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import httpx


@dataclass(frozen=True, slots=True)
class RankedDocument:
    """Documento recuperado por el retriever con su puntuación de relevancia."""

    doc_id: str
    title: str
    text: str
    relevance_score: float


@dataclass(frozen=True, slots=True)
class PositionEvalItem:
    """Caso de evaluación QA multi-documento al estilo NaturalQuestions (Paper 01 §2.1)."""

    question: str
    answer: str
    gold_doc: RankedDocument
    distractors: tuple[RankedDocument, ...]


@dataclass(frozen=True, slots=True)
class PositionSweepReport:
    """Métricas de exactitud por posición y detección del perfil en U."""

    total_docs: int
    accuracies_by_position: dict[int, float]
    primacy_accuracy: float
    middle_accuracy: float
    recency_accuracy: float
    closed_book_accuracy: float
    is_u_shaped: bool


@dataclass(frozen=True, slots=True)
class LayoutComparison:
    """Comparación de exactitud entre evidencia atrapada en el medio vs. extremos."""

    naive_middle_accuracy: float
    reordered_edges_accuracy: float
    accuracy_gain: float


@runtime_checkable
class QAReaderModel(Protocol):
    """Protocolo inyectable para un modelo lector de QA sobre documentos en contexto."""

    def answer(self, question: str, documents: Sequence[RankedDocument]) -> str:
        """Responde `question` condicionada a la lista ordenada `documents`."""
        ...


def truncate_top_k(
    documents: Sequence[RankedDocument],
    *,
    top_k: int | None = None,
) -> list[RankedDocument]:
    """Ordena descendente por `relevance_score` (estable) sin mutar y recorta a `top_k`."""
    raise NotImplementedError("TODO: Implementa truncate_top_k en starter.py")


def reorder_lost_in_middle(
    documents: Sequence[RankedDocument],
    *,
    top_k: int | None = None,
) -> list[RankedDocument]:
    """Ordena los documentos más relevantes hacia los extremos (`[d0, d2, d4, ..., d3, d1]`).

    Tras ordenar descendente por `relevance_score` y aplicar `top_k`, coloca:
    - Índices pares (`0, 2, 4, ...`) al inicio en orden ascendente (primacy).
    - Índices impares (`1, 3, 5, ...`) al final en orden descendente (recency).
    """
    raise NotImplementedError("TODO: Implementa reorder_lost_in_middle en starter.py")


def format_context_prompt(
    question: str,
    documents: Sequence[RankedDocument],
    *,
    query_aware: bool = False,
) -> str:
    """Formatea el prompt de Multi-Document QA (Paper 01 Figura 2 y §4.2).

    Cada documento se formatea como `Document [i](Title: <title>) <text>` (1-indexado).
    Si `query_aware=True`, incluye `Question: <question>` también antes de los documentos.
    """
    raise NotImplementedError("TODO: Implementa format_context_prompt en starter.py")


def paper01_u_curve_accuracy(
    position: int,
    total_docs: int,
    *,
    primacy_acc: float = 0.758,
    middle_acc: float = 0.538,
    recency_acc: float = 0.632,
) -> float:
    """Calcula la exactitud teórica de la curva en U de Liu et al. (2023).

    Reglas:
    - Valida `total_docs >= 1` y `0 <= position < total_docs`.
    - `total_docs == 1` -> `primacy_acc`.
    - `total_docs == 2` -> `primacy_acc` si `position == 0` si no `recency_acc`.
    - `total_docs >= 3` -> `mid_idx = (total_docs - 1) // 2`, `x = position / (total_docs - 1)`,
      `x_mid = mid_idx / (total_docs - 1)`:
      - si `x <= x_mid`: `middle_acc + (primacy_acc - middle_acc) * ((x_mid - x) / x_mid) ** 2`
      - si `x > x_mid`: `middle_acc + (recency_acc - middle_acc) * ((x - x_mid) / (1.0 - x_mid)) ** 2`
    """
    raise NotImplementedError("TODO: Implementa paper01_u_curve_accuracy en starter.py")


class UShapedPositionMockReader:
    """Simulador determinista offline que replica la curva U de Paper 01 (75.8% -> 53.8% -> 63.2%)."""

    def __init__(
        self,
        *,
        gold_answers: Mapping[str, str],
        closed_book_accuracy: float = 0.561,
        primacy_acc: float = 0.758,
        middle_acc: float = 0.538,
        recency_acc: float = 0.632,
    ) -> None:
        self.gold_answers = dict(gold_answers)
        self.closed_book_accuracy = float(closed_book_accuracy)
        self.primacy_acc = float(primacy_acc)
        self.middle_acc = float(middle_acc)
        self.recency_acc = float(recency_acc)

    @staticmethod
    def _question_draw(question: str) -> float:
        digest = hashlib.blake2b(question.encode("utf-8"), digest_size=8).digest()
        return (int.from_bytes(digest, "big") % 100_000) / 100_000.0

    def answer(self, question: str, documents: Sequence[RankedDocument]) -> str:
        """Devuelve la respuesta si el sorteo determinista cae bajo la curva posicional."""
        gold = self.gold_answers.get(question, "")
        if not gold:
            return "Unknown."
        draw = self._question_draw(question)
        if not documents:
            prob = self.closed_book_accuracy
        else:
            matching_probs = [
                paper01_u_curve_accuracy(
                    idx,
                    len(documents),
                    primacy_acc=self.primacy_acc,
                    middle_acc=self.middle_acc,
                    recency_acc=self.recency_acc,
                )
                for idx, doc in enumerate(documents)
                if gold.lower() in doc.text.lower()
            ]
            prob = max(matching_probs) if matching_probs else self.closed_book_accuracy * 0.5
        if draw < prob:
            return f"Based on the provided search results: {gold}"
        return "Insufficient evidence in context."


def evaluate_position_curve(
    items: Sequence[PositionEvalItem],
    reader: QAReaderModel,
    *,
    positions: Sequence[int] | None = None,
) -> PositionSweepReport:
    """Evalúa `reader` variando la posición del documento dorado dentro de los distractores."""
    raise NotImplementedError("TODO: Implementa evaluate_position_curve en starter.py")


def compare_naive_vs_edges_layout(
    items: Sequence[PositionEvalItem],
    reader: QAReaderModel,
    *,
    middle_position: int | None = None,
    top_k: int | None = None,
) -> LayoutComparison:
    """Compara exactitud con el documento dorado en `middle_position` vs. `reorder_lost_in_middle`."""
    raise NotImplementedError("TODO: Implementa compare_naive_vs_edges_layout en starter.py")


class OpenAIQAReader:
    """Cliente HTTP de QA multi-documento compatible con `/chat/completions`."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
        query_aware: bool = False,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("`api_key` must be a non-empty string.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("`model` must be a non-empty string.")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("`base_url` must be a non-empty string.")
        if isinstance(timeout, bool) or timeout <= 0.0:
            raise ValueError("`timeout` must be positive.")
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.base_url = base_url.rstrip("/")
        self.query_aware = query_aware
        self.timeout = float(timeout)
        self._transport = transport

    def answer(self, question: str, documents: Sequence[RankedDocument]) -> str:
        """Formatea el prompt con `format_context_prompt` y consulta `/chat/completions`."""
        raise NotImplementedError("TODO: Implementa OpenAIQAReader.answer en starter.py")
