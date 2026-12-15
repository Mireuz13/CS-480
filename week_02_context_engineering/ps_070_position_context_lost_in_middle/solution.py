"""Solución de referencia para #70: Put the Answer Where the Model Will Read It."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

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
    if top_k is not None and (isinstance(top_k, bool) or top_k <= 0):
        raise ValueError("`top_k` must be a positive integer when provided.")
    ranked = sorted(documents, key=lambda doc: doc.relevance_score, reverse=True)
    return ranked[:top_k] if top_k is not None else ranked


def reorder_lost_in_middle(
    documents: Sequence[RankedDocument],
    *,
    top_k: int | None = None,
) -> list[RankedDocument]:
    """Ordena los documentos más relevantes hacia los extremos (`[d0, d2, d4, ..., d3, d1]`)."""
    ranked = truncate_top_k(documents, top_k=top_k)
    if len(ranked) <= 2:
        return ranked
    left = [ranked[i] for i in range(0, len(ranked), 2)]
    right = [ranked[i] for i in range(1, len(ranked), 2)]
    right.reverse()
    return [*left, *right]


def format_context_prompt(
    question: str,
    documents: Sequence[RankedDocument],
    *,
    query_aware: bool = False,
) -> str:
    """Formatea el prompt de Multi-Document QA (Paper 01 Figura 2 y §4.2)."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("`question` must be a non-empty string.")
    lines = [
        "Write a high-quality answer for the given question using only the provided search "
        "results (some of which might be irrelevant)."
    ]
    if query_aware:
        lines.append(f"Question: {question.strip()}")
    for idx, doc in enumerate(documents, start=1):
        lines.append(f"Document [{idx}](Title: {doc.title}) {doc.text}")
    lines.append(f"Question: {question.strip()}")
    lines.append("Answer:")
    return "\n".join(lines)


def paper01_u_curve_accuracy(
    position: int,
    total_docs: int,
    *,
    primacy_acc: float = 0.758,
    middle_acc: float = 0.538,
    recency_acc: float = 0.632,
) -> float:
    """Calcula la exactitud teórica de la curva en U de Liu et al. (2023)."""
    if isinstance(total_docs, bool) or total_docs < 1:
        raise ValueError("`total_docs` must be at least 1.")
    if isinstance(position, bool) or not (0 <= position < total_docs):
        raise ValueError(f"`position` must be in [0, {total_docs - 1}].")
    if total_docs == 1:
        return float(primacy_acc)
    if total_docs == 2:
        return float(primacy_acc if position == 0 else recency_acc)

    mid_idx = (total_docs - 1) // 2
    x = position / (total_docs - 1)
    x_mid = mid_idx / (total_docs - 1)
    if x <= x_mid:
        return float(middle_acc + (primacy_acc - middle_acc) * ((x_mid - x) / x_mid) ** 2)
    return float(middle_acc + (recency_acc - middle_acc) * ((x - x_mid) / (1.0 - x_mid)) ** 2)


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
    if not items:
        raise ValueError("`items` must be non-empty.")

    total_docs = len(items[0].distractors) + 1
    for item in items:
        if len(item.distractors) + 1 != total_docs:
            raise ValueError("All evaluation items must share the same total document count.")

    mid_idx = (total_docs - 1) // 2
    if positions is None:
        target_positions = sorted({0, mid_idx, total_docs - 1})
    else:
        target_positions = list(positions)
        if not target_positions:
            raise ValueError("`positions` cannot be empty.")
        for pos in target_positions:
            if isinstance(pos, bool) or not (0 <= pos < total_docs):
                raise ValueError(f"Position {pos} out of range [0, {total_docs - 1}].")

    accuracies: dict[int, float] = {}
    for pos in target_positions:
        hits = 0
        for item in items:
            context = list(item.distractors)
            context.insert(pos, item.gold_doc)
            prediction = reader.answer(item.question, context)
            if item.answer.lower() in prediction.lower():
                hits += 1
        accuracies[pos] = hits / len(items)

    closed_hits = 0
    for item in items:
        closed_pred = reader.answer(item.question, ())
        if item.answer.lower() in closed_pred.lower():
            closed_hits += 1
    closed_acc = closed_hits / len(items)

    primacy_acc = accuracies.get(0, max(accuracies.values()))
    recency_acc = accuracies.get(total_docs - 1, accuracies[target_positions[-1]])
    middle_acc = accuracies.get(mid_idx, min(accuracies.values()))
    is_u = primacy_acc > middle_acc and recency_acc > middle_acc

    return PositionSweepReport(
        total_docs=total_docs,
        accuracies_by_position=accuracies,
        primacy_accuracy=primacy_acc,
        middle_accuracy=middle_acc,
        recency_accuracy=recency_acc,
        closed_book_accuracy=closed_acc,
        is_u_shaped=is_u,
    )


def compare_naive_vs_edges_layout(
    items: Sequence[PositionEvalItem],
    reader: QAReaderModel,
    *,
    middle_position: int | None = None,
    top_k: int | None = None,
) -> LayoutComparison:
    """Compara exactitud con el documento dorado en `middle_position` vs. `reorder_lost_in_middle`."""
    if not items:
        raise ValueError("`items` must be non-empty.")

    naive_hits = 0
    edge_hits = 0
    for item in items:
        total_docs = len(item.distractors) + 1
        mid_idx = (total_docs - 1) // 2 if middle_position is None else middle_position
        if not (0 <= mid_idx < total_docs):
            raise ValueError(f"`middle_position` {mid_idx} out of range [0, {total_docs - 1}].")

        naive_context = list(item.distractors)
        naive_context.insert(mid_idx, item.gold_doc)
        if item.answer.lower() in reader.answer(item.question, naive_context).lower():
            naive_hits += 1

        reordered = reorder_lost_in_middle([item.gold_doc, *item.distractors], top_k=top_k)
        if item.answer.lower() in reader.answer(item.question, reordered).lower():
            edge_hits += 1

    naive_acc = naive_hits / len(items)
    edges_acc = edge_hits / len(items)
    return LayoutComparison(
        naive_middle_accuracy=naive_acc,
        reordered_edges_accuracy=edges_acc,
        accuracy_gain=edges_acc - naive_acc,
    )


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
        prompt = format_context_prompt(question, documents, query_aware=self.query_aware)
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.0,
            "max_tokens": 64,
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(transport=self._transport, timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise ValueError(f"QA HTTP request failed: {exc}") from exc

        if response.status_code >= 400:
            raise ValueError(
                f"QA endpoint returned HTTP {response.status_code}: {response.text}"
            )

        try:
            body = response.json()
            reply = body["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"Unexpected QA API response format: {exc}") from exc

        if not isinstance(reply, str):
            raise ValueError("QA model reply content must be a string.")
        return reply.strip()
