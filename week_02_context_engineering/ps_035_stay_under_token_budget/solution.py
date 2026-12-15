"""Solución de referencia para #35: Stay Under the Token Budget."""
from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

MESSAGE_OVERHEAD_TOKENS = 4
PRIMING_OVERHEAD_TOKENS = 2

_WORD_RE = re.compile(r"[a-z0-9]+")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_DIVIDER_LINE_RE = re.compile(r"^[\s\-_=*~`#|]{3,}$")
_BOILERPLATE_PREFIXES = (
    "disclaimer:",
    "confidential",
    "all rights reserved",
    "copyright ",
    "internal use only",
    "note: this document is provided",
    "this document is provided for general informational purposes",
)
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "de",
        "del",
        "el",
        "en",
        "es",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "la",
        "las",
        "los",
        "of",
        "on",
        "or",
        "para",
        "por",
        "que",
        "the",
        "to",
        "un",
        "una",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "with",
        "y",
    }
)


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


def _tokenize_keywords(text: str) -> set[str]:
    tokens = _WORD_RE.findall(text.lower())
    filtered = {tok for tok in tokens if tok not in _STOPWORDS and len(tok) > 1}
    return filtered or set(tokens)


def compress_text(text: str) -> str:
    """Compacta espacios, eliminando divisores, comentarios HTML y líneas repetidas/boilerplate."""
    cleaned = _HTML_COMMENT_RE.sub(" ", text)
    kept_lines: list[str] = []
    seen_lines: set[str] = set()

    for raw_line in cleaned.splitlines():
        normalized = _MULTI_SPACE_RE.sub(" ", raw_line).strip()
        if not normalized:
            continue
        if _DIVIDER_LINE_RE.match(normalized):
            continue
        lower_line = normalized.lower()
        if any(lower_line.startswith(prefix) for prefix in _BOILERPLATE_PREFIXES):
            continue
        if lower_line in seen_lines:
            continue
        seen_lines.add(lower_line)
        kept_lines.append(normalized)

    return " ".join(kept_lines)


def _score_document(query_terms: set[str], query_lower: str, title: str, content: str, retriever_score: float | None) -> float:
    title_terms = _tokenize_keywords(title)
    content_terms = _tokenize_keywords(content)
    combined_terms = title_terms | content_terms

    if query_terms:
        overlap_title = len(query_terms & title_terms)
        overlap_all = len(query_terms & combined_terms)
        recall = overlap_all / len(query_terms)
        title_bonus = 0.25 * (overlap_title / len(query_terms))
        density = min(1.0, overlap_all / math.sqrt(len(content_terms) + 1))
        lexical = 0.65 * recall + 0.20 * density + title_bonus
    else:
        lexical = 0.0

    # Pequeño bono si frases de 2+ palabras clave aparecen en el contenido/título
    combined_text_lower = f"{title} {content}".lower()
    if len(query_lower) >= 6 and query_lower in combined_text_lower:
        lexical += 0.2

    if retriever_score is not None:
        clamped_ret = max(0.0, min(1.0, float(retriever_score)))
        return 0.40 * clamped_ret + 0.60 * min(1.2, lexical)
    return lexical


def _score_example(query_terms: set[str], ex: FewShotExample) -> float:
    if not query_terms:
        return 0.0
    ex_terms = _tokenize_keywords(f"{ex.category} {ex.input_text}")
    return len(query_terms & ex_terms) / len(query_terms)


def _order_lost_in_the_middle(items: Sequence[tuple[int, ContextDocument, str]]) -> list[tuple[int, ContextDocument, str]]:
    """Reordena `[d1, d2, d3, d4, d5]` -> `[d1, d3, d5, d4, d2]` (Primacy + Recency, Paper 01)."""
    left = list(items[0::2])
    right = list(reversed(items[1::2]))
    return left + right


def _truncate_text_to_fit(prefix: str, content: str, max_chars: int) -> str | None:
    budget_for_content = max_chars - len(prefix)
    if budget_for_content < 24:
        return None
    if len(content) <= budget_for_content:
        return prefix + content
    clipped = content[: max(0, budget_for_content - 3)].rstrip()
    return f"{prefix}{clipped}..."


def _render_user_prompt(
    *,
    query_clean: str,
    rendered_examples: Sequence[str],
    rendered_docs: Sequence[str],
) -> str:
    parts: list[str] = []
    if rendered_examples:
        parts.append("Examples:\n" + "\n".join(rendered_examples))
    if rendered_docs:
        parts.append("Context:\n" + "\n".join(rendered_docs))
    parts.append(f"Question: {query_clean}")
    return "\n\n".join(parts)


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
    """Ensambla un prompt optimizado bajo el presupuesto neto de tokens y Paper 01."""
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
    sys_clean = compress_text(system_instruction) or system_instruction.strip()
    query_clean = compress_text(query) or query.strip()

    minimal_messages = [
        {"role": "system", "content": sys_clean},
        {"role": "user", "content": _render_user_prompt(query_clean=query_clean, rendered_examples=(), rendered_docs=())},
    ]
    base_tokens = estimate_messages_tokens(minimal_messages)
    if base_tokens > available_input_budget:
        raise ValueError(
            f"Minimal system+query prompt consumes {base_tokens} tokens, exceeding "
            f"available input budget of {available_input_budget} tokens."
        )

    query_terms = _tokenize_keywords(query_clean)
    query_lower = query_clean.lower()

    # 1. Deduplicar y comprimir documentos (conservando el de mayor relevancia si hay duplicados)
    dropped_duplicates = 0
    deduped_docs: dict[str, tuple[float, ContextDocument, str]] = {}
    for doc in documents:
        comp_content = compress_text(doc.content)
        comp_title = compress_text(doc.title)
        fingerprint = " ".join(_WORD_RE.findall(comp_content.lower())) or comp_content.lower()
        score = _score_document(query_terms, query_lower, comp_title, comp_content, doc.retriever_score)

        existing = deduped_docs.get(fingerprint)
        if existing is None:
            deduped_docs[fingerprint] = (score, doc, f"[{doc.doc_id}] {comp_title}: {comp_content}")
        else:
            dropped_duplicates += 1
            if score > existing[0]:
                deduped_docs[fingerprint] = (score, doc, f"[{doc.doc_id}] {comp_title}: {comp_content}")

    ranked_docs = sorted(
        deduped_docs.values(),
        key=lambda item: (-item[0], estimate_tokens(item[2]), item[1].doc_id),
    )

    # 2. Deduplicar y rankear ejemplos few-shot
    deduped_examples: dict[tuple[str, str], tuple[float, FewShotExample, str]] = {}
    for ex in examples:
        in_clean = compress_text(ex.input_text)
        out_clean = compress_text(ex.output_text)
        key = (in_clean.lower(), out_clean.lower())
        score = _score_example(query_terms, ex)
        rendered_ex = f"- {in_clean} => {out_clean}"
        if key in deduped_examples:
            dropped_duplicates += 1
            if score > deduped_examples[key][0]:
                deduped_examples[key] = (score, ex, rendered_ex)
        else:
            deduped_examples[key] = (score, ex, rendered_ex)

    ranked_examples = sorted(
        deduped_examples.values(),
        key=lambda item: (-item[0], estimate_tokens(item[2]), item[1].example_id),
    )

    # 3. Empaquetar documentos relevantes primero (con reserva modesta para ejemplos si hay holgura)
    remaining_tokens = available_input_budget - base_tokens
    example_reserve = 0
    if ranked_examples and max_examples > 0 and remaining_tokens > 160:
        example_reserve = min(90, int(remaining_tokens * 0.20))

    doc_budget = max(0, remaining_tokens - example_reserve)
    # Descontar cabecera "Context:\n" (~4 tokens)
    doc_section_overhead = 4 if ranked_docs and max_docs > 0 else 0
    doc_budget_usable = max(0, doc_budget - doc_section_overhead)

    chosen_docs_ranked: list[tuple[int, ContextDocument, str]] = []
    used_doc_tokens = 0
    for rank_idx, (score, doc, rendered_line) in enumerate(ranked_docs):
        if len(chosen_docs_ranked) >= max_docs:
            break
        if score <= 0.0 and chosen_docs_ranked:
            continue
        cost = estimate_tokens(rendered_line) + 1
        if used_doc_tokens + cost <= doc_budget_usable:
            chosen_docs_ranked.append((rank_idx, doc, rendered_line))
            used_doc_tokens += cost
        elif not chosen_docs_ranked and doc_budget_usable >= 12:
            # Si ni el mejor documento cabe entero, recorta controladamente para no perderlo
            comp_title = compress_text(doc.title)
            comp_content = compress_text(doc.content)
            prefix = f"[{doc.doc_id}] {comp_title}: "
            clipped = _truncate_text_to_fit(prefix, comp_content, (doc_budget_usable - 1) * 4)
            if clipped is not None:
                chosen_docs_ranked.append((rank_idx, doc, clipped))
                used_doc_tokens += estimate_tokens(clipped) + 1

    # 4. Empaquetar ejemplos en el presupuesto restante
    used_so_far = estimate_messages_tokens(
        [
            {"role": "system", "content": sys_clean},
            {
                "role": "user",
                "content": _render_user_prompt(
                    query_clean=query_clean,
                    rendered_examples=(),
                    rendered_docs=[item[2] for item in chosen_docs_ranked],
                ),
            },
        ]
    )
    chosen_examples: list[tuple[FewShotExample, str]] = []
    for _, ex, rendered_ex in ranked_examples:
        if len(chosen_examples) >= max_examples:
            break
        candidate_user = _render_user_prompt(
            query_clean=query_clean,
            rendered_examples=[*(item[1] for item in chosen_examples), rendered_ex],
            rendered_docs=[item[2] for item in chosen_docs_ranked],
        )
        candidate_tokens = estimate_messages_tokens(
            [{"role": "system", "content": sys_clean}, {"role": "user", "content": candidate_user}]
        )
        if candidate_tokens <= available_input_budget:
            chosen_examples.append((ex, rendered_ex))
            used_so_far = candidate_tokens

    # Si quedó presupuesto sin usar en ejemplos, intentar añadir otro documento relevante
    if len(chosen_docs_ranked) < max_docs and used_so_far < available_input_budget:
        already_ids = {item[1].doc_id for item in chosen_docs_ranked}
        for rank_idx, (score, doc, rendered_line) in enumerate(ranked_docs):
            if len(chosen_docs_ranked) >= max_docs:
                break
            if doc.doc_id in already_ids or score <= 0.0:
                continue
            candidate_docs = [*chosen_docs_ranked, (rank_idx, doc, rendered_line)]
            candidate_user = _render_user_prompt(
                query_clean=query_clean,
                rendered_examples=[item[1] for item in chosen_examples],
                rendered_docs=[item[2] for item in candidate_docs],
            )
            candidate_tokens = estimate_messages_tokens(
                [{"role": "system", "content": sys_clean}, {"role": "user", "content": candidate_user}]
            )
            if candidate_tokens <= available_input_budget:
                chosen_docs_ranked.append((rank_idx, doc, rendered_line))
                already_ids.add(doc.doc_id)
                used_so_far = candidate_tokens

    # 5. Ordenar documentos seleccionados contra "Lost in the Middle" ([1, 3, ..., 4, 2])
    ordered_docs = _order_lost_in_the_middle(chosen_docs_ranked)

    # 6. Verificación de seguridad estricta para garantizar `estimated <= available_input_budget`
    while True:
        user_content = _render_user_prompt(
            query_clean=query_clean,
            rendered_examples=[item[1] for item in chosen_examples],
            rendered_docs=[item[2] for item in ordered_docs],
        )
        messages = [
            {"role": "system", "content": sys_clean},
            {"role": "user", "content": user_content},
        ]
        estimated = estimate_messages_tokens(messages)
        if estimated <= available_input_budget:
            break
        if chosen_examples:
            chosen_examples.pop()
        elif ordered_docs:
            # Expulsar el documento de menor relevancia (el de mayor rank_idx)
            worst_pos = max(range(len(ordered_docs)), key=lambda i: ordered_docs[i][0])
            ordered_docs.pop(worst_pos)
        else:
            break

    return BudgetedPromptResult(
        messages=messages,
        selected_doc_ids=tuple(item[1].doc_id for item in ordered_docs),
        selected_example_ids=tuple(item[0].example_id for item in chosen_examples),
        estimated_input_tokens=estimated,
        available_input_budget=available_input_budget,
        within_budget=(estimated <= available_input_budget),
        dropped_duplicates=dropped_duplicates,
    )
