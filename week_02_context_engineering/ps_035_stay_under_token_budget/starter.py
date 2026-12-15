"""#35: Stay Under the Token Budget (ps_035_stay_under_token_budget).

Semana: week_02_context_engineering
Modo: optimize | Stack: agent | Dificultad: medium

`starter.py` provee una implementación funcional pero ingenua: incluye todos los
documentos, ejemplos y texto verboso sin deduplicar, comprimir ni priorizar por
relevancia/posición, por lo que falla los tests `@pytest.mark.optimize`.

Tu misión: optimiza `build_budgeted_prompt` para cumplir estrictamente el presupuesto
de tokens (`estimated_input_tokens <= available_input_budget`), eliminar duplicados y
mantener alta cobertura de evidencia en las posiciones extremas (Paper 01).
Ejecuta:
    .venv/bin/pytest week_02_context_engineering/ps_035_stay_under_token_budget -v -m "not live"
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

MESSAGE_OVERHEAD_TOKENS = 4
PRIMING_OVERHEAD_TOKENS = 2


@dataclass(frozen=True, slots=True)
class ContextDocument:
    """Documento recuperado candidato para inyectarse en el prompt."""

    doc_id: str
    title: str
    content: str
    retriever_score: float | None = None


@dataclass(frozen=True, slots=True)
class FewShotExample:
    """Ejemplo few-shot candidato para guiar formato o razonamiento."""

    example_id: str
    input_text: str
    output_text: str
    category: str = ""


@dataclass(frozen=True, slots=True)
class BudgetedPromptResult:
    """Prompt ensamblado junto con métricas verificables de presupuesto."""

    messages: list[dict[str, str]]
    selected_doc_ids: tuple[str, ...]
    selected_example_ids: tuple[str, ...]
    estimated_input_tokens: int
    available_input_budget: int
    within_budget: bool
    dropped_duplicates: int = 0


def estimate_tokens(text: str) -> int:
    """Estima deterministamente los tokens de un texto (`ceil(len / 4)`)."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def estimate_messages_tokens(messages: Sequence[Mapping[str, str]]) -> int:
    """Estima los tokens totales de una lista de mensajes incluyendo framing."""
    total = PRIMING_OVERHEAD_TOKENS if messages else 0
    for msg in messages:
        role = msg.get("role", "")
        content = msg.get("content", "")
        total += MESSAGE_OVERHEAD_TOKENS + estimate_tokens(role) + estimate_tokens(content)
    return total


def build_budgeted_prompt(
    *,
    system_instruction: str,
    query: str,
    documents: Sequence[ContextDocument],
    examples: Sequence[FewShotExample] = (),
    max_context_tokens: int = 1024,
    reserve_output_tokens: int = 256,
    max_docs: int = 6,
    max_examples: int = 2,
) -> BudgetedPromptResult:
    """Implementación base INGENUA (funcional pero excede el presupuesto de tokens).

    Incluye todos los documentos y ejemplos sin deduplicar, comprimir, filtrar por
    relevancia ni reordenar contra *Lost in the Middle*. Optimízala para respetar
    `max_context_tokens - reserve_output_tokens` sin perder evidencia clave.
    """
    if isinstance(max_context_tokens, bool) or max_context_tokens <= 0:
        raise ValueError("`max_context_tokens` must be a positive integer.")
    if isinstance(reserve_output_tokens, bool) or reserve_output_tokens < 0:
        raise ValueError("`reserve_output_tokens` must be a non-negative integer.")
    if reserve_output_tokens >= max_context_tokens:
        raise ValueError("`reserve_output_tokens` must be less than `max_context_tokens`.")
    if isinstance(max_docs, bool) or max_docs < 0:
        raise ValueError("`max_docs` must be a non-negative integer.")
    if isinstance(max_examples, bool) or max_examples < 0:
        raise ValueError("`max_examples` must be a non-negative integer.")
    if not isinstance(system_instruction, str) or not system_instruction.strip():
        raise ValueError("`system_instruction` must be a non-empty string.")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("`query` must be a non-empty string.")

    available_input_budget = max_context_tokens - reserve_output_tokens

    verbose_system = (
        "You are a very careful and thorough AI assistant. "
        "Please read every single instruction, example, and reference document below "
        "in full detail before formulating your final answer.\n\n"
        f"{system_instruction}"
    )

    sections: list[str] = []
    selected_examples: list[str] = []
    for ex in examples:
        selected_examples.append(ex.example_id)
        sections.append(
            f"Detailed Few-Shot Example [{ex.example_id}] (Category: {ex.category or 'general'}):\n"
            f"Sample User Input: {ex.input_text}\n"
            f"Expected Assistant Output: {ex.output_text}\n"
            "================================================================================"
        )

    selected_docs: list[str] = []
    for doc in documents:
        selected_docs.append(doc.doc_id)
        sections.append(
            f"Background Reference Document [{doc.doc_id}] (Title: {doc.title}):\n"
            f"{doc.content}\n"
            "--------------------------------------------------------------------------------"
        )

    sections.append(f"Current User Question to Answer Carefully:\n{query}")
    user_content = "\n\n".join(sections)

    messages = [
        {"role": "system", "content": verbose_system},
        {"role": "user", "content": user_content},
    ]
    estimated = estimate_messages_tokens(messages)

    return BudgetedPromptResult(
        messages=messages,
        selected_doc_ids=tuple(selected_docs),
        selected_example_ids=tuple(selected_examples),
        estimated_input_tokens=estimated,
        available_input_budget=available_input_budget,
        within_budget=(estimated <= available_input_budget),
        dropped_duplicates=0,
    )
