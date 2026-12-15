"""Tests for #123 — Corrective Retrieval-Augmented Generation (CRAG)."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_123_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RetrievedPassage = mod.RetrievedPassage
grade_retrieval = mod.grade_retrieval
split_into_strips = mod.split_into_strips
run_crag = mod.run_crag


class _MockEval:
    def __init__(self, doc_scores: dict[str, float], strip_scores: dict[str, float]) -> None:
        self._doc_scores = doc_scores
        self._strip_scores = strip_scores

    def score_passage(self, query: str, passage: RetrievedPassage) -> float:
        return self._doc_scores[passage.doc_id]

    def score_strip(self, query: str, strip_text: str) -> float:
        for k, v in self._strip_scores.items():
            if k in strip_text:
                return v
        return 0.0


class _MockWeb:
    def __init__(self, rewritten: str, results: list[RetrievedPassage]) -> None:
        self._rewritten = rewritten
        self._results = results
        self.called = 0

    def rewrite_query(self, query: str) -> str:
        return self._rewritten

    def search_external(self, rewritten_query: str) -> Sequence[RetrievedPassage]:
        self.called += 1
        return self._results


def test_grade_retrieval_three_actions() -> None:
    assert grade_retrieval([0.82, 0.40, 0.15]) == "correct"
    assert grade_retrieval([0.55, 0.45]) == "ambiguous"
    assert grade_retrieval([0.25, 0.18, 0.12]) == "incorrect"
    assert grade_retrieval([]) == "incorrect"


def test_correct_mode_skips_web_and_prunes_unrelated_strips() -> None:
    docs = [
        RetrievedPassage("d1", "v2.1 rate limit is 60 req/s. Legacy XML parser removed in 2020."),
        RetrievedPassage("d2", "Completely unrelated footer."),
    ]
    ev = _MockEval(
        {"d1": 0.85, "d2": 0.15},
        {"rate limit": 0.92, "Legacy XML": 0.10},
    )
    web = _MockWeb("rewritten", [])
    out = run_crag("What is the API rate limit?", docs, ev, web)
    assert out.verdict == "correct"
    assert out.used_local_docs is True
    assert out.used_external_search is False
    assert web.called == 0
    assert len(out.kept_strips) == 1
    assert "60 req/s" in out.kept_strips[0].text
    assert "Legacy XML" not in out.recomposed_context


def test_incorrect_mode_purges_all_local_docs_and_uses_external() -> None:
    """Slide 5 sanity check: [0.25, 0.18, 0.12] -> INCORRECT, purge all local, search external."""
    docs = [
        RetrievedPassage("d1_stale", "Stale 2021 guess must never survive."),
        RetrievedPassage("d2", "Wrong guide."),
        RetrievedPassage("d3", "Irrelevant."),
    ]
    ev = _MockEval(
        {"d1_stale": 0.25, "d2": 0.18, "d3": 0.12},
        {"Stale 2021": 0.99, "Official external": 0.95},
    )
    web = _MockWeb(
        "official rate limit spec 2026",
        [RetrievedPassage("web_1", "Official external doc fixes limit at 100 req/s.")],
    )
    out = run_crag("rate limit?", docs, ev, web)
    assert out.verdict == "incorrect"
    assert out.used_local_docs is False
    assert out.used_external_search is True
    assert out.rewritten_query == "official rate limit spec 2026"
    assert all(s.origin == "external" for s in out.kept_strips)
    assert "Stale 2021" not in out.recomposed_context
    assert "100 req/s" in out.recomposed_context


def test_ambiguous_mode_blends_refined_local_and_external_strips() -> None:
    docs = [RetrievedPassage("local_mid", "Partial local detail useful.")]
    ev = _MockEval(
        {"local_mid": 0.55},
        {"Partial local": 0.80, "External piece": 0.90},
    )
    web = _MockWeb("q rewritten", [RetrievedPassage("web_2", "External piece completes spec.")])
    out = run_crag("detail?", docs, ev, web)
    assert out.verdict == "ambiguous"
    assert out.used_local_docs is True
    assert out.used_external_search is True
    assert {s.origin for s in out.kept_strips} == {"local", "external"}


def test_validation_guards() -> None:
    with pytest.raises(ValueError):
        grade_retrieval([0.5], upper_threshold=0.2, lower_threshold=0.5)
    with pytest.raises(ValueError):
        run_crag("  ", [], _MockEval({}, {}), _MockWeb("", []))
    assert split_into_strips("API v1.2 is live. Rate is 10.5 req/s.") == [
        "API v1.2 is live.",
        "Rate is 10.5 req/s.",
    ]
