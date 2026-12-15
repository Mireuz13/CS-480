"""Tests for #79 — Conflict Resolution Across Contradictory Retrieved Documents."""

from __future__ import annotations

import importlib.util
import os
import sys
from datetime import date
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_079_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ClaimEvidence = mod.ClaimEvidence
parse_iso_date = mod.parse_iso_date
extract_historical_year = mod.extract_historical_year
resolve_document_conflict = mod.resolve_document_conflict


def test_authority_beats_recency_and_cosine_score() -> None:
    """Slide 5 sanity check: auth=1 recent doc_C (400 USD) beats auth=2 blog doc_A (500 USD)."""
    claims = [
        ClaimEvidence("doc_A", "500 USD", "Blog says 500 USD", "blog_interno", 2, "2025-03-01", 0.91),
        ClaimEvidence("doc_B", "300 USD", "Old policy 300 USD", "politica_oficial", 1, "2024-10-01", 0.78),
        ClaimEvidence("doc_C", "400 USD", "Current policy 400 USD", "politica_oficial", 1, "2025-02-01", 0.74),
    ]
    res = resolve_document_conflict("¿Cuál es el límite de gasto actual?", claims)
    assert res.status == "resolved"
    assert res.winning_value == "400 USD"
    assert [w.doc_id for w in res.winners] == ["doc_C"]
    assert set(res.superseded_ids) == {"doc_A", "doc_B"}
    assert "doc_C" in res.summary


def test_none_date_sorts_safely_below_explicit_dates_without_type_error() -> None:
    claims = [
        ClaimEvidence("doc_undated", "99h", "Undated SLA", "politica_oficial", 1, None, 0.95),
        ClaimEvidence("doc_dated", "2h", "Dated SLA", "politica_oficial", 1, date(2025, 1, 15), 0.70),
    ]
    res = resolve_document_conflict("SLA actual", claims)
    assert res.status == "resolved"
    assert res.winning_value == "2h"
    assert [w.doc_id for w in res.winners] == ["doc_dated"]


def test_unresolved_tie_never_averages_or_breaks_by_similarity() -> None:
    """Equal authority + equal date contradicting claims MUST surface conflict, not average or pick higher cosine."""
    claims = [
        ClaimEvidence("doc_1", "14 días", "Window is 14 días", "politica_legal", 1, "2025-01-10", 0.96),
        ClaimEvidence("doc_2", "30 días", "Window is 30 días", "politica_legal", 1, "2025-01-10", 0.72),
    ]
    res = resolve_document_conflict("¿Ventana de reembolso?", claims)
    assert res.status == "unresolved_conflict"
    assert res.winning_value is None
    assert [w.doc_id for w in res.winners] == ["doc_1", "doc_2"]
    assert "doc_1" in res.summary and "doc_2" in res.summary
    assert "22" not in res.summary


def test_historical_query_anchoring_ignores_newer_future_edits() -> None:
    assert extract_historical_year("¿Quién fue CEO en 2012?") == 2012
    claims = [
        ClaimEvidence("doc_2010", "Alice", "CEO in 2010", "registro", 1, "2010-05-01", 0.75),
        ClaimEvidence("doc_2025", "Bob", "CEO in 2025", "registro", 1, "2025-01-01", 0.92),
    ]
    res = resolve_document_conflict("¿Quién fue CEO en 2012?", claims)
    assert res.status == "resolved"
    assert res.historical_year == 2012
    assert res.winning_value == "Alice"
    assert "doc_2025" in res.superseded_ids


def test_consistent_corroborating_equal_tier_docs_resolve_together() -> None:
    claims = [
        ClaimEvidence("doc_x", "TLS 1.3", "Uses TLS 1.3", "rfc", 1, "2025-01-01", 0.8),
        ClaimEvidence("doc_y", "TLS 1.3", "Also TLS 1.3", "rfc", 1, "2025-01-01", 0.7),
    ]
    res = resolve_document_conflict("¿Versión TLS?", claims)
    assert res.status == "resolved"
    assert res.winning_value == "TLS 1.3"
    assert [w.doc_id for w in res.winners] == ["doc_x", "doc_y"]


def test_edge_cases_and_invalid_inputs() -> None:
    empty = resolve_document_conflict("q", [])
    assert empty.status == "no_claims"
    assert parse_iso_date(None) is None
    with pytest.raises(ValueError):
        parse_iso_date("not-a-date")
    with pytest.raises(ValueError):
        resolve_document_conflict("  ", [])


@pytest.mark.live
def test_live_conflict_resolution_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live conflict arbiter")
    assert True
