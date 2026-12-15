"""Suite determinista pytest para #35: Stay Under the Token Budget.

Tests base verifican la corrección funcional (deben pasar tanto en `starter.py`
como en `solution.py`). Tests `@pytest.mark.optimize` exigen cotas estrictas de
presupuesto, deduplicación, compresión y posicionamiento Paper 01 (fallan en `starter.py`).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ContextDocument = mod.ContextDocument
FewShotExample = mod.FewShotExample
BudgetedPromptResult = mod.BudgetedPromptResult
estimate_tokens = mod.estimate_tokens
estimate_messages_tokens = mod.estimate_messages_tokens
build_budgeted_prompt = mod.build_budgeted_prompt


def _make_lost_in_middle_corpus() -> tuple[str, str, list[ContextDocument], list[FewShotExample], str]:
    """Construye un corpus realista estilo Paper 01 con distractores, duplicados y oro en el medio."""
    query = "Who won the 1901 Nobel Prize in Physics and what discovery earned it?"
    gold_answer_token = "Wilhelm Conrad Röntgen"

    filler_padding = (
        "Disclaimer: Internal archive copy.\n"
        "----------------------------------------\n"
        "This document is provided for general informational purposes only.\n"
        "All rights reserved.\n"
    )

    docs: list[ContextDocument] = []
    for i in range(1, 17):
        if i == 8:
            # Evidencia clave enterrada en el medio (posición 8 de 16) + un duplicado en pos 12
            docs.append(
                ContextDocument(
                    doc_id="doc_gold",
                    title="Nobel Prize in Physics 1901",
                    content=(
                        f"{filler_padding}"
                        "The first Nobel Prize in Physics in 1901 was awarded to Wilhelm Conrad Röntgen "
                        "of Germany in recognition of the extraordinary services rendered by the discovery "
                        "of X-rays (Röntgen rays).\n"
                        "The first Nobel Prize in Physics in 1901 was awarded to Wilhelm Conrad Röntgen "
                        "of Germany in recognition of the extraordinary services rendered by the discovery "
                        "of X-rays (Röntgen rays)."
                    ),
                    retriever_score=0.94,
                )
            )
        elif i == 12:
            docs.append(
                ContextDocument(
                    doc_id="doc_gold_dup",
                    title="Nobel Prize in Physics 1901 Mirror",
                    content=(
                        "The first Nobel Prize in Physics in 1901 was awarded to Wilhelm Conrad Röntgen "
                        "of Germany in recognition of the extraordinary services rendered by the discovery "
                        "of X-rays (Röntgen rays)."
                    ),
                    retriever_score=0.81,
                )
            )
        elif i in (3, 14):
            docs.append(
                ContextDocument(
                    doc_id=f"doc_dist_{i}",
                    title="European Gastronomy History",
                    content=(
                        f"{filler_padding}"
                        "Artisan sourdough fermentation relies on wild lactobacilli and ambient humidity "
                        "across regional bakeries in Lyon and Vienna during winter harvests."
                    ),
                    retriever_score=0.55 if i == 3 else 0.12,
                )
            )
        elif i in (4, 9):
            # Duplicado entre distractores
            docs.append(
                ContextDocument(
                    doc_id=f"doc_dup_dist_{i}",
                    title="Physics Department Catalog",
                    content=(
                        f"{filler_padding}"
                        "Undergraduate laboratory orientation covers oscilloscope safety, optical benches, "
                        "and weekly seminar attendance policies for incoming students."
                    ),
                    retriever_score=0.42,
                )
            )
        else:
            docs.append(
                ContextDocument(
                    doc_id=f"doc_noise_{i}",
                    title=f"Science Archive Entry {i}",
                    content=(
                        f"{filler_padding}"
                        f"Archive record {i} discusses chemistry conferences, botanical taxonomy, "
                        f"meteorology stations, and unrelated committee minutes from sector {i}."
                    ),
                    retriever_score=0.20 + (0.01 * i),
                )
            )

    examples = [
        FewShotExample(
            example_id="ex_nobel",
            category="physics",
            input_text="Who won the 1921 Nobel Prize in Physics?",
            output_text="Albert Einstein for the photoelectric effect.",
        ),
        FewShotExample(
            example_id="ex_nobel_dup",
            category="physics",
            input_text="Who won the 1921 Nobel Prize in Physics?",
            output_text="Albert Einstein for the photoelectric effect.",
        ),
        FewShotExample(
            example_id="ex_cooking",
            category="cooking",
            input_text="How long to bake sourdough bread?",
            output_text="Bake 35 minutes at 230C.",
        ),
        FewShotExample(
            example_id="ex_sports",
            category="sports",
            input_text="When was the first marathon held?",
            output_text="At the 1896 Summer Olympics.",
        ),
    ]

    return (
        "Answer the question concisely using only verified evidence.",
        query,
        docs,
        examples,
        gold_answer_token,
    )


def _simulate_paper01_reader_accuracy(
    rendered_doc_ids: tuple[str, ...],
    gold_doc_ids: set[str],
    total_tokens: int,
    budget: int,
) -> float:
    """Simula la curva en U de Paper 01 (primacy/recency alto, caída severa en medio y exceso de tokens)."""
    if not any(doc_id in gold_doc_ids for doc_id in rendered_doc_ids):
        return 0.0

    gold_positions = [idx for idx, doc_id in enumerate(rendered_doc_ids) if doc_id in gold_doc_ids]
    n = len(rendered_doc_ids)

    best_pos_score = 0.0
    for pos in gold_positions:
        if n <= 2 or pos == 0 or pos == n - 1:
            pos_score = 0.95
        else:
            # Distancia normalizada al centro (0.0 en el centro exacto, 1.0 en los extremos)
            rel = pos / (n - 1)
            edge_proximity = abs(rel - 0.5) * 2.0
            pos_score = 0.52 + 0.38 * (edge_proximity**1.5)
        best_pos_score = max(best_pos_score, pos_score)

    # Penalización por saturación/sobrecarga de contexto cuando supera presupuesto o mete demasiado ruido
    distractor_penalty = max(0, n - 8) * 0.015
    budget_penalty = 0.25 if total_tokens > budget else 0.0
    return max(0.0, min(1.0, best_pos_score - distractor_penalty - budget_penalty))


def test_functional_prompt_preserves_system_query_and_gold_evidence() -> None:
    system_inst = "Answer accurately using the context."
    query = "Which database engine was chosen?"
    docs = [
        ContextDocument("d1", "DB Decision", "The team selected PostgreSQL 16 for ACID guarantees.", 0.95),
        ContextDocument("d2", "Office Hours", "Tuesday coffee chat starts at 10am.", 0.10),
    ]
    examples = [
        FewShotExample("e1", "Which queue?", "Redis Streams.", category="architecture"),
    ]

    res = build_budgeted_prompt(
        system_instruction=system_inst,
        query=query,
        documents=docs,
        examples=examples,
        max_context_tokens=1024,
        reserve_output_tokens=256,
    )
    assert isinstance(res, BudgetedPromptResult)
    assert [m["role"] for m in res.messages] == ["system", "user"]
    assert system_inst in res.messages[0]["content"]
    assert query in res.messages[1]["content"]
    assert "PostgreSQL 16" in res.messages[1]["content"]
    assert "d1" in res.selected_doc_ids
    assert res.available_input_budget == 768
    assert res.estimated_input_tokens == estimate_messages_tokens(res.messages)


def test_token_estimation_helpers_are_consistent_and_deterministic() -> None:
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcde") == 2
    msgs = [{"role": "system", "content": "abcd"}, {"role": "user", "content": "abcdefgh"}]
    # priming(2) + msg1(overhead 4 + "system"(2) + "abcd"(1)) + msg2(overhead 4 + "user"(1) + "abcdefgh"(2)) = 16
    assert estimate_messages_tokens(msgs) == 2 + (4 + 2 + 1) + (4 + 1 + 2)


def test_empty_documents_and_examples_still_produces_valid_prompt() -> None:
    res = build_budgeted_prompt(
        system_instruction="Be brief.",
        query="What is 2 + 2?",
        documents=[],
        examples=[],
        max_context_tokens=512,
        reserve_output_tokens=128,
    )
    assert [m["role"] for m in res.messages] == ["system", "user"]
    assert "What is 2 + 2?" in res.messages[1]["content"]
    assert res.selected_doc_ids == ()
    assert res.selected_example_ids == ()
    assert res.within_budget is True


def test_input_validation_rejects_invalid_budgets_and_empty_query() -> None:
    docs = [ContextDocument("d1", "T", "Body")]
    with pytest.raises(ValueError):
        build_budgeted_prompt(
            system_instruction="Sys",
            query="Q",
            documents=docs,
            max_context_tokens=256,
            reserve_output_tokens=256,
        )
    with pytest.raises(ValueError):
        build_budgeted_prompt(
            system_instruction="Sys",
            query="   ",
            documents=docs,
        )
    with pytest.raises(ValueError):
        build_budgeted_prompt(
            system_instruction="  ",
            query="Q",
            documents=docs,
        )


@pytest.mark.optimize
def test_handles_oversized_top_document_without_exceeding_budget() -> None:
    huge_doc = ContextDocument(
        doc_id="doc_huge",
        title="Incident Postmortem",
        content=(
            "Root cause: Redis connection pool exhausted at 03:14 UTC due to missing idle timeout. "
            + ("Verbose trace line repeating context noise without new facts. " * 45)
        ),
        retriever_score=0.95,
    )
    res = build_budgeted_prompt(
        system_instruction="Summarize root cause.",
        query="What was the root cause of the outage?",
        documents=[huge_doc],
        examples=[],
        max_context_tokens=320,
        reserve_output_tokens=120,
        max_docs=3,
        max_examples=0,
    )
    assert res.available_input_budget == 200
    assert res.within_budget is True
    assert res.estimated_input_tokens <= 200
    assert estimate_messages_tokens(res.messages) <= 200
    assert "Redis connection pool exhausted" in res.messages[1]["content"]


@pytest.mark.optimize
def test_paper01_u_curve_places_top_docs_at_primacy_and_recency_edges() -> None:
    _, query, docs, examples, _ = _make_lost_in_middle_corpus()
    # Agrega un segundo documento relevante sobre Nobel para verificar bordes [primacy, ..., recency]
    docs_with_second_gold = [
        *docs,
        ContextDocument(
            doc_id="doc_nobel_context",
            title="X-Rays Discovery Date",
            content="Röntgen discovered X-rays in 1895 before receiving the 1901 Nobel Prize in Physics.",
            retriever_score=0.89,
        ),
    ]
    res = build_budgeted_prompt(
        system_instruction="Answer using verified context.",
        query=query,
        documents=docs_with_second_gold,
        examples=examples,
        max_context_tokens=720,
        reserve_output_tokens=200,
        max_docs=5,
        max_examples=1,
    )
    assert res.within_budget is True
    assert len(res.selected_doc_ids) >= 2
    edge_ids = {res.selected_doc_ids[0], res.selected_doc_ids[-1]}
    assert "doc_gold" in edge_ids
    assert "doc_nobel_context" in edge_ids


@pytest.mark.optimize
def test_stays_strictly_under_tight_token_budget_on_bloated_corpus() -> None:
    sys_inst, query, docs, examples, gold_answer = _make_lost_in_middle_corpus()
    res = build_budgeted_prompt(
        system_instruction=sys_inst,
        query=query,
        documents=docs,
        examples=examples,
        max_context_tokens=640,
        reserve_output_tokens=200,
        max_docs=5,
        max_examples=1,
    )

    assert res.available_input_budget == 440
    assert res.within_budget is True
    assert res.estimated_input_tokens <= 440
    assert estimate_messages_tokens(res.messages) <= 440
    assert len(res.selected_doc_ids) <= 5
    assert len(res.selected_example_ids) <= 1
    assert gold_answer in res.messages[1]["content"]


@pytest.mark.optimize
def test_deduplicates_and_compresses_tokens_at_least_55_percent_vs_naive_ceiling() -> None:
    sys_inst, query, docs, examples, gold_answer = _make_lost_in_middle_corpus()
    res = build_budgeted_prompt(
        system_instruction=sys_inst,
        query=query,
        documents=docs,
        examples=examples,
        max_context_tokens=768,
        reserve_output_tokens=256,
        max_docs=6,
        max_examples=2,
    )

    assert res.dropped_duplicates >= 3
    assert len(set(res.selected_doc_ids)) == len(res.selected_doc_ids)
    assert res.within_budget is True
    # El corpus crudo supera los 1,300+ tokens; la versión optimizada debe mantenerse <= 512 tokens.
    assert res.estimated_input_tokens <= 512
    assert gold_answer in res.messages[1]["content"]


@pytest.mark.optimize
def test_paper01_edge_positioning_and_multi_query_coverage_benchmark() -> None:
    """Evalúa 5 consultas con evidencia enterrada en medio; exige cobertura >= 1.0 y Paper 01 score >= 0.85."""
    scenarios = [
        (
            "Who won the 1901 Nobel Prize in Physics?",
            "Wilhelm Conrad Röntgen",
            "doc_gold",
            "Nobel Physics 1901",
            "Wilhelm Conrad Röntgen won the first Nobel Prize in Physics in 1901 for discovering X-rays.",
        ),
        (
            "What is the maximum monthly cloud budget approved for staging?",
            "$200/month",
            "doc_budget",
            "Staging Cloud Policy",
            "Engineering approved PostgreSQL 16 on eu-west-1 with a strict maximum cloud budget of $200/month.",
        ),
        (
            "Which HTTP status codes trigger exponential backoff retries?",
            "429 and 503",
            "doc_retry",
            "Retry Runbook",
            "Client retry middleware triggers exponential backoff with jitter on HTTP 429 and 503 responses only.",
        ),
        (
            "What embedding dimension does BGE-small-en-v1.5 output?",
            "384 dimensions",
            "doc_embed",
            "Embedding Spec",
            "BGE-small-en-v1.5 outputs dense vectors of 384 dimensions normalized with L2 cosine similarity.",
        ),
        (
            "Which file holds the MCP server tool schemas?",
            "mcp/<serverName>",
            "doc_mcp",
            "MCP Layout",
            "Each MCP server stores JSON tool schemas inside mcp/<serverName> alongside instructions.md.",
        ),
    ]

    total_reader_score = 0.0
    covered = 0

    for idx, (query, answer_snippet, gold_id, gold_title, gold_text) in enumerate(scenarios):
        padding = "Disclaimer: Archive copy.\n------------------------\nAll rights reserved.\n"
        noise_docs = [
            ContextDocument(
                doc_id=f"noise_{idx}_{k}",
                title=f"Unrelated Report {k}",
                content=f"{padding}Quarterly logistics report {k} covers warehouse pallets and shipping lanes.",
                retriever_score=0.35 - (0.01 * k),
            )
            for k in range(16)
        ]
        # Inserta la evidencia clave en el medio exacto (posición 8 de 17) y un duplicado en posición 12
        candidates = [
            *noise_docs[:8],
            ContextDocument(gold_id, gold_title, f"{padding}{gold_text}", retriever_score=0.88),
            *noise_docs[8:11],
            ContextDocument(f"{gold_id}_dup", gold_title, gold_text, retriever_score=0.72),
            *noise_docs[11:],
        ]

        res = build_budgeted_prompt(
            system_instruction="Answer concisely using provided context only.",
            query=query,
            documents=candidates,
            examples=[],
            max_context_tokens=560,
            reserve_output_tokens=160,
            max_docs=5,
            max_examples=0,
        )

        assert res.within_budget is True
        assert res.estimated_input_tokens <= 400
        assert estimate_messages_tokens(res.messages) <= 400

        if answer_snippet in res.messages[1]["content"]:
            covered += 1

        total_reader_score += _simulate_paper01_reader_accuracy(
            res.selected_doc_ids,
            {gold_id, f"{gold_id}_dup"},
            res.estimated_input_tokens,
            res.available_input_budget,
        )

    coverage_rate = covered / len(scenarios)
    avg_reader_score = total_reader_score / len(scenarios)
    assert coverage_rate >= 0.90
    assert avg_reader_score >= 0.85
