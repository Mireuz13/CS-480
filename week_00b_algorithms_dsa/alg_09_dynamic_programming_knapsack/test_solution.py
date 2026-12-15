"""Suite determinista pytest para alg_09: Context Packing con Knapsack 0/1.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import math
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
pack_context_knapsack = mod.pack_context_knapsack


def test_defeats_greedy_by_score_to_token_ratio_trap() -> None:
    # A tiene mejor densidad (60/6 = 10.0), B y C tienen 9.0, pero B + C = 90 > 60.
    docs = [
        ContextDocument("A", tokens=6, score=60.0),
        ContextDocument("B", tokens=5, score=45.0),
        ContextDocument("C", tokens=5, score=45.0),
    ]
    max_score, selected = pack_context_knapsack(docs, token_budget=10)
    assert max_score == pytest.approx(90.0)
    assert [d.doc_id for d in selected] == ["B", "C"]
    assert sum(d.tokens for d in selected) <= 10


def test_defeats_greedy_by_raw_score_trap() -> None:
    # X tiene el mayor score individual (50), pero ocupa 9/10 tokens y bloquea Y + Z (80).
    docs = [
        ContextDocument("X", tokens=9, score=50.0),
        ContextDocument("Y", tokens=5, score=40.0),
        ContextDocument("Z", tokens=5, score=40.0),
    ]
    max_score, selected = pack_context_knapsack(docs, token_budget=10)
    assert max_score == pytest.approx(80.0)
    assert [d.doc_id for d in selected] == ["Y", "Z"]


def test_defeats_both_greedy_heuristics_on_larger_instance() -> None:
    # Presupuesto 50:
    # - greedy por ratio elige d0 (ratio 2.0, tokens 30, score 60) + d3 (tokens 15, score 19.5) = 79.5
    # - greedy por score elige d0 (60) + d3 (19.5) = 79.5
    # - DP óptimo elige d1 + d2 (tokens 25 + 25 = 50, score 48 + 47 = 95.0)
    docs = [
        ContextDocument("d0", tokens=30, score=60.0),
        ContextDocument("d1", tokens=25, score=48.0),
        ContextDocument("d2", tokens=25, score=47.0),
        ContextDocument("d3", tokens=15, score=19.5),
        ContextDocument("d4", tokens=12, score=14.0),
    ]
    max_score, selected = pack_context_knapsack(docs, token_budget=50)
    assert max_score == pytest.approx(95.0)
    assert [d.doc_id for d in selected] == ["d1", "d2"]


def test_preserves_original_document_order() -> None:
    docs = [
        ContextDocument("first", tokens=3, score=12.0, content="intro"),
        ContextDocument("skip", tokens=8, score=10.0, content="noise"),
        ContextDocument("middle", tokens=4, score=15.0, content="spec"),
        ContextDocument("last", tokens=3, score=11.0, content="summary"),
    ]
    max_score, selected = pack_context_knapsack(docs, token_budget=10)
    assert max_score == pytest.approx(38.0)
    assert [d.doc_id for d in selected] == ["first", "middle", "last"]


def test_zero_one_constraint_does_not_reuse_single_document() -> None:
    docs = [ContextDocument("only_once", tokens=4, score=25.0)]
    max_score, selected = pack_context_knapsack(docs, token_budget=12)
    assert max_score == pytest.approx(25.0)
    assert len(selected) == 1
    assert selected[0].doc_id == "only_once"


def test_zero_token_documents_and_zero_budget() -> None:
    docs = [
        ContextDocument("meta_free", tokens=0, score=3.5),
        ContextDocument("regular", tokens=4, score=10.0),
        ContextDocument("zero_worthless", tokens=0, score=0.0),
    ]
    max_score, selected = pack_context_knapsack(docs, token_budget=0)
    assert max_score == pytest.approx(3.5)
    assert [d.doc_id for d in selected] == ["meta_free"]

    max_score_4, selected_4 = pack_context_knapsack(docs, token_budget=4)
    assert max_score_4 == pytest.approx(13.5)
    assert [d.doc_id for d in selected_4] == ["meta_free", "regular"]


def test_empty_documents_and_oversized_documents() -> None:
    assert pack_context_knapsack([], token_budget=100) == (0.0, [])
    docs = [
        ContextDocument("too_big_1", tokens=11, score=100.0),
        ContextDocument("too_big_2", tokens=50, score=500.0),
    ]
    assert pack_context_knapsack(docs, token_budget=10) == (0.0, [])


def test_invalid_inputs_raise_value_error() -> None:
    valid_doc = ContextDocument("ok", tokens=2, score=1.0)
    with pytest.raises(ValueError):
        pack_context_knapsack([valid_doc], token_budget=-1)
    with pytest.raises(ValueError):
        pack_context_knapsack([valid_doc], token_budget=True)
    with pytest.raises(ValueError):
        pack_context_knapsack([ContextDocument("neg_tok", tokens=-1, score=1.0)], token_budget=5)
    with pytest.raises(ValueError):
        pack_context_knapsack([ContextDocument("neg_score", tokens=1, score=-0.1)], token_budget=5)
    with pytest.raises(ValueError):
        pack_context_knapsack([ContextDocument("nan_score", tokens=1, score=math.nan)], token_budget=5)
