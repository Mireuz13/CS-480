"""Suite determinista pytest para #70: Put the Answer Where the Model Will Read It.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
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
RankedDocument = mod.RankedDocument
PositionEvalItem = mod.PositionEvalItem
PositionSweepReport = mod.PositionSweepReport
LayoutComparison = mod.LayoutComparison
UShapedPositionMockReader = mod.UShapedPositionMockReader
OpenAIQAReader = mod.OpenAIQAReader
truncate_top_k = mod.truncate_top_k
reorder_lost_in_middle = mod.reorder_lost_in_middle
format_context_prompt = mod.format_context_prompt
paper01_u_curve_accuracy = mod.paper01_u_curve_accuracy
evaluate_position_curve = mod.evaluate_position_curve
compare_naive_vs_edges_layout = mod.compare_naive_vs_edges_layout


def _make_doc(idx: int, score: float, text: str | None = None) -> Any:
    return RankedDocument(
        doc_id=f"d{idx}",
        title=f"Doc {idx}",
        text=text or f"Distractor passage number {idx} about unrelated history.",
        relevance_score=score,
    )


def _build_paper01_eval_suite(n_questions: int = 800, n_docs: int = 20) -> tuple[list[Any], dict[str, str]]:
    items: list[Any] = []
    answers: dict[str, str] = {}
    for i in range(n_questions):
        question = f"Who won physics award #{i:04d}?"
        answer = f"Laureate_{i:04d}"
        answers[question] = answer
        gold = RankedDocument(
            doc_id=f"gold_{i}",
            title=f"Nobel {i}",
            text=f"In record #{i:04d}, the prize was awarded to {answer} in Stockholm.",
            relevance_score=0.99,
        )
        distractors = tuple(_make_doc(k, 0.80 - k * 0.02) for k in range(n_docs - 1))
        items.append(
            PositionEvalItem(
                question=question,
                answer=answer,
                gold_doc=gold,
                distractors=distractors,
            )
        )
    return items, answers


def test_reorder_lost_in_middle_small_and_standard_lengths() -> None:
    assert reorder_lost_in_middle([]) == []
    d0 = _make_doc(0, 0.99)
    d1 = _make_doc(1, 0.90)
    d2 = _make_doc(2, 0.80)
    d3 = _make_doc(3, 0.70)
    d4 = _make_doc(4, 0.60)
    d5 = _make_doc(5, 0.50)

    assert [d.doc_id for d in reorder_lost_in_middle([d0])] == ["d0"]
    assert [d.doc_id for d in reorder_lost_in_middle([d0, d1])] == ["d0", "d1"]
    assert [d.doc_id for d in reorder_lost_in_middle([d0, d1, d2])] == ["d0", "d2", "d1"]
    assert [d.doc_id for d in reorder_lost_in_middle([d0, d1, d2, d3, d4])] == [
        "d0",
        "d2",
        "d4",
        "d3",
        "d1",
    ]
    assert [d.doc_id for d in reorder_lost_in_middle([d0, d1, d2, d3, d4, d5])] == [
        "d0",
        "d2",
        "d4",
        "d5",
        "d3",
        "d1",
    ]


def test_reorder_sorts_unsorted_input_truncates_top_k_and_preserves_input() -> None:
    docs = [
        _make_doc(2, 0.70),
        _make_doc(0, 0.95),
        _make_doc(4, 0.50),
        _make_doc(1, 0.85),
        _make_doc(3, 0.60),
    ]
    snapshot = list(docs)
    reordered = reorder_lost_in_middle(docs, top_k=4)

    assert docs == snapshot
    assert [d.doc_id for d in reordered] == ["d0", "d2", "d3", "d1"]

    truncated = truncate_top_k(docs, top_k=3)
    assert [d.doc_id for d in truncated] == ["d0", "d1", "d2"]
    with pytest.raises(ValueError):
        truncate_top_k(docs, top_k=0)


def test_format_context_prompt_standard_and_query_aware() -> None:
    docs = [
        RankedDocument("1", "Physics", "Rontgen won in 1901.", 0.9),
        RankedDocument("2", "Chemistry", "Hoff won in 1901.", 0.5),
    ]
    std = format_context_prompt("who got physics?", docs, query_aware=False)
    assert std.count("Question: who got physics?") == 1
    assert "Document [1](Title: Physics) Rontgen won in 1901." in std
    assert "Document [2](Title: Chemistry) Hoff won in 1901." in std

    qa = format_context_prompt("who got physics?", docs, query_aware=True)
    assert qa.count("Question: who got physics?") == 2
    assert qa.index("Question: who got physics?") < qa.index("Document [1]")


def test_paper01_u_curve_accuracy_matches_empirical_anchors() -> None:
    assert paper01_u_curve_accuracy(0, 20) == pytest.approx(0.758, abs=1e-6)
    assert paper01_u_curve_accuracy(9, 20) == pytest.approx(0.538, abs=1e-6)
    assert paper01_u_curve_accuracy(19, 20) == pytest.approx(0.632, abs=1e-6)
    assert paper01_u_curve_accuracy(4, 20) > paper01_u_curve_accuracy(9, 20)
    assert paper01_u_curve_accuracy(14, 20) > paper01_u_curve_accuracy(9, 20)

    with pytest.raises(ValueError):
        paper01_u_curve_accuracy(20, 20)


def test_evaluate_position_curve_replicates_paper01_u_shape_below_closed_book() -> None:
    items, answers = _build_paper01_eval_suite(n_questions=800, n_docs=20)
    reader = UShapedPositionMockReader(gold_answers=answers, closed_book_accuracy=0.561)

    report = evaluate_position_curve(items, reader, positions=(0, 4, 9, 14, 19))
    assert report.total_docs == 20
    assert report.is_u_shaped is True
    assert report.primacy_accuracy == pytest.approx(0.758, abs=0.04)
    assert report.middle_accuracy == pytest.approx(0.538, abs=0.04)
    assert report.recency_accuracy == pytest.approx(0.632, abs=0.04)
    assert report.closed_book_accuracy == pytest.approx(0.561, abs=0.04)
    assert report.middle_accuracy < report.closed_book_accuracy < report.recency_accuracy < report.primacy_accuracy


def test_compare_naive_vs_edges_layout_recovers_accuracy_and_beats_closed_book() -> None:
    items, answers = _build_paper01_eval_suite(n_questions=600, n_docs=20)
    reader = UShapedPositionMockReader(gold_answers=answers, closed_book_accuracy=0.561)

    comparison = compare_naive_vs_edges_layout(items, reader, middle_position=9, top_k=6)
    assert comparison.naive_middle_accuracy == pytest.approx(0.538, abs=0.04)
    assert comparison.reordered_edges_accuracy == pytest.approx(0.758, abs=0.04)
    assert comparison.accuracy_gain >= 0.15


def test_reorder_places_top_two_documents_at_both_ends_for_multi_doc_synthesis() -> None:
    # Caso de síntesis donde el mejor doc (#1) y el segundo mejor (#2) deben ambos quedar en extremos
    docs = [_make_doc(i, 1.0 - i * 0.05) for i in range(10)]
    reordered = reorder_lost_in_middle(docs)
    assert reordered[0].doc_id == "d0"
    assert reordered[-1].doc_id == "d1"
    # Los documentos de menor relevancia (d8, d9) quedan atrapados en el centro
    middle_ids = {d.doc_id for d in reordered[4:6]}
    assert middle_ids == {"d8", "d9"}


def test_openai_qa_reader_with_mock_transport_and_errors() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Wilhelm Conrad Röntgen"}}]},
        )

    reader = OpenAIQAReader(
        api_key="sk-qa",
        model="gpt-4o-mini",
        query_aware=True,
        transport=httpx.MockTransport(handler),
    )
    docs = reorder_lost_in_middle(
        [
            RankedDocument("1", "Physics", "1901 prize: Wilhelm Conrad Röntgen.", 0.95),
            RankedDocument("2", "Distractor", "Unrelated sports trivia.", 0.20),
        ]
    )
    ans = reader.answer("Who won the first Nobel Prize in Physics?", docs)
    assert ans == "Wilhelm Conrad Röntgen"
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["auth"] == "Bearer sk-qa"
    prompt_sent = captured["body"]["messages"][0]["content"]
    assert prompt_sent.count("Question: Who won the first Nobel Prize in Physics?") == 2

    err_reader = OpenAIQAReader(
        api_key="sk-qa",
        transport=httpx.MockTransport(lambda req: httpx.Response(429, text="rate limited")),
    )
    with pytest.raises(ValueError):
        err_reader.answer("Who won?", docs)


def test_validation_guards_for_empty_inputs_and_invalid_positions() -> None:
    items, answers = _build_paper01_eval_suite(n_questions=5, n_docs=5)
    reader = UShapedPositionMockReader(gold_answers=answers)

    with pytest.raises(ValueError):
        evaluate_position_curve([], reader)
    with pytest.raises(ValueError):
        evaluate_position_curve(items, reader, positions=[10])
    with pytest.raises(ValueError):
        compare_naive_vs_edges_layout(items, reader, middle_position=9)
    with pytest.raises(ValueError):
        format_context_prompt("   ", [])


def test_stable_tie_breaking_when_relevance_scores_are_equal() -> None:
    docs = [
        _make_doc(10, 0.8),
        _make_doc(20, 0.8),
        _make_doc(30, 0.8),
        _make_doc(40, 0.8),
    ]
    reordered = reorder_lost_in_middle(docs)
    assert [d.doc_id for d in reordered] == ["d10", "d30", "d40", "d20"]


@pytest.mark.live
def test_live_lost_in_the_middle_qa() -> None:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        pytest.skip("Set OPENAI_API_KEY to execute the live Lost-in-the-Middle QA test.")

    reader = OpenAIQAReader(
        api_key=api_key,
        model=os.environ.get("CS480_OPENAI_MODEL", "gpt-4o-mini"),
    )
    gold = RankedDocument(
        doc_id="gold",
        title="Nobel Laureates",
        text="The first Nobel Prize in Physics was awarded in 1901 to Wilhelm Conrad Röntgen.",
        relevance_score=0.99,
    )
    distractors = [
        RankedDocument(f"dist_{i}", f"Topic {i}", f"Random filler fact number {i}.", 0.5 - i * 0.01)
        for i in range(8)
    ]
    ordered = reorder_lost_in_middle([*distractors, gold], top_k=6)
    answer = reader.answer("Who got the first Nobel Prize in Physics?", ordered)
    assert "röntgen" in answer.lower() or "rontgen" in answer.lower()
