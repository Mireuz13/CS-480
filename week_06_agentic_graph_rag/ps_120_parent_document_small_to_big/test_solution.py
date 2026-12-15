"""Tests for #120 — Parent-Document Retrieval (Small-to-Big)."""

from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_120_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ParentDocument = mod.ParentDocument
ChildChunk = mod.ChildChunk
build_child_chunks = mod.build_child_chunks
retrieve_parent_documents = mod.retrieve_parent_documents


def test_dedupes_multiple_children_of_same_parent_using_max_score() -> None:
    """Slide 5 sanity check: 3 hits on P_billing + 1 hit on P_sla -> [P_billing, P_sla]."""
    parents = {
        "P_billing": ParentDocument("P_billing", "Full billing chapter with Legacy exception."),
        "P_sla": ParentDocument("P_sla", "Full SLA section with 4h response target."),
        "P_legacy": ParentDocument("P_legacy", "Archived legacy chapter."),
    }
    children = [
        ChildChunk("c1", "P_billing", "billing rule 1", (0.94, math.sqrt(1 - 0.94**2))),
        ChildChunk("c2", "P_billing", "billing rule 2", (0.91, math.sqrt(1 - 0.91**2))),
        ChildChunk("c3", "P_billing", "billing rule 3", (0.88, math.sqrt(1 - 0.88**2))),
        ChildChunk("c4", "P_sla", "sla 4h guarantee", (0.83, math.sqrt(1 - 0.83**2))),
        ChildChunk("c5", "P_legacy", "old fee", (0.79, math.sqrt(1 - 0.79**2))),
    ]

    res = retrieve_parent_documents((1.0, 0.0), children, parents, top_k_parents=2, child_pool_k=4)
    assert [m.parent.parent_id for m in res.matches] == ["P_billing", "P_sla"]
    assert math.isclose(res.matches[0].score, 0.94, rel_tol=1e-6)
    assert res.matches[0].best_child_id == "c1"
    assert res.orphaned_child_ids == ()


def test_max_beats_length_bias_of_verbose_documents() -> None:
    """Concise doc with 1 sharp child (0.99) beats verbose doc with 5 mediocre children (0.4)."""
    parents = {
        "P_concise": ParentDocument("P_concise", "Exact rule."),
        "P_verbose": ParentDocument("P_verbose", "Long appendix."),
    }
    children = [
        ChildChunk("con_0", "P_concise", "exact hit", (0.99, 0.14)),
    ] + [
        ChildChunk(f"verb_{i}", "P_verbose", "noise", (0.40, 0.91)) for i in range(5)
    ]
    res = retrieve_parent_documents((1.0, 0.0), children, parents, top_k_parents=2, child_pool_k=10)
    assert [m.parent.parent_id for m in res.matches] == ["P_concise", "P_verbose"]


def test_orphaned_child_chunks_are_skipped_safely_without_key_error() -> None:
    parents = {"P_alive": ParentDocument("P_alive", "Live parent")}
    children = [
        ChildChunk("orphan_1", "P_deleted", "stale chunk", (1.0, 0.0)),
        ChildChunk("alive_1", "P_alive", "live chunk", (0.8, 0.6)),
    ]
    res = retrieve_parent_documents((1.0, 0.0), children, parents, top_k_parents=2)
    assert res.orphaned_child_ids == ("orphan_1",)
    assert [m.parent.parent_id for m in res.matches] == ["P_alive"]


def test_build_child_chunks_splits_with_overlap() -> None:
    parents = [ParentDocument("p1", "w0 w1 w2 w3 w4 w5 w6 w7 w8 w9")]
    chunks = build_child_chunks(parents, lambda t: [1.0, float(len(t))], child_size_words=4, overlap_words=2)
    assert len(chunks) == 4
    assert all(c.parent_id == "p1" for c in chunks)
    assert "w2 w3" in chunks[1].text


def test_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        retrieve_parent_documents([], [], {})
    with pytest.raises(ValueError):
        retrieve_parent_documents((1.0, 0.0), [], {}, top_k_parents=-1)
    with pytest.raises(ValueError):
        retrieve_parent_documents((1.0, 0.0), [], {}, top_k_parents=True)
    with pytest.raises(ValueError):
        build_child_chunks([], lambda _: [1.0], child_size_words=4, overlap_words=4)
