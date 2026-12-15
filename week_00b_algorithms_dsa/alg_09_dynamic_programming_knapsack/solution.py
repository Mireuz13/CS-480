"""Solución de referencia para alg_09: Context Packing con Knapsack 0/1."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ContextDocument:
    """Documento candidato para ser empaquetado en la ventana de contexto."""

    doc_id: str
    tokens: int
    score: float
    content: str = ""


def pack_context_knapsack(
    documents: Sequence[ContextDocument],
    token_budget: int,
) -> tuple[float, list[ContextDocument]]:
    """Selecciona el subconjunto óptimo de documentos mediante DP 0/1 dentro de `token_budget`."""
    if isinstance(token_budget, bool) or token_budget < 0:
        raise ValueError(f"token_budget must be an int >= 0, got {token_budget!r}.")

    for doc in documents:
        if isinstance(doc.tokens, bool) or doc.tokens < 0:
            raise ValueError(
                f"Document {doc.doc_id!r} has invalid tokens {doc.tokens!r}; must be int >= 0."
            )
        if not math.isfinite(doc.score) or doc.score < 0.0:
            raise ValueError(
                f"Document {doc.doc_id!r} has invalid score {doc.score!r}; must be finite >= 0."
            )

    if not documents:
        return (0.0, [])

    dp: list[float] = [0.0] * (token_budget + 1)
    # Bitmask por capacidad `w`: bit `idx` activo indica que `documents[idx]` fue seleccionado.
    selected_masks: list[int] = [0] * (token_budget + 1)

    for idx, doc in enumerate(documents):
        cost = doc.tokens
        if cost > token_budget:
            continue
        score = float(doc.score)
        bit = 1 << idx
        for w in range(token_budget, cost - 1, -1):
            candidate = dp[w - cost] + score
            if candidate > dp[w]:
                dp[w] = candidate
                selected_masks[w] = selected_masks[w - cost] | bit

    best_mask = selected_masks[token_budget]
    selected_docs = [doc for idx, doc in enumerate(documents) if (best_mask >> idx) & 1]
    return (float(dp[token_budget]), selected_docs)
