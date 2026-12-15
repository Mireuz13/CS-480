"""Tests for #44 — Selective Long-Term Memory."""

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
    module_name = f"ps_044_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
CandidateMemory = mod.CandidateMemory
SelectiveMemoryStore = mod.SelectiveMemoryStore
check_memgpt_pressure = mod.check_memgpt_pressure


class _StaticExtractor:
    def __init__(self, batches: dict[str, list[CandidateMemory]]) -> None:
        self._batches = batches

    def extract_candidates(self, turn_text: str) -> Sequence[CandidateMemory]:
        return self._batches.get(turn_text, [])


def test_memgpt_pressure_and_selective_ingestion_matches_slide5() -> None:
    """Slide 5 sanity check: 740/1000 warning, location Lisboa->Tokio supersedes old slot, sk-test blocked."""
    assert check_memgpt_pressure(600, 1000) == "ok"
    assert check_memgpt_pressure(740, 1000) == "memory_pressure_warning"
    assert check_memgpt_pressure(1000, 1000) == "flush_required"

    store = SelectiveMemoryStore(min_importance=0.6)
    turn1 = "Vivo en Lisboa"
    turn2 = "Hola! Me mudé de Lisboa a Tokio y mi API key temporal es sk-test-9999abcdef."
    extractor = _StaticExtractor(
        {
            turn1: [CandidateMemory("location", "User lives in Lisboa", 0.9)],
            turn2: [
                CandidateMemory(None, "Hola!", 0.15),
                CandidateMemory("location", "User moved to Tokio", 0.95),
                CandidateMemory("api_key", "API key es sk-test-9999abcdef", 0.99),
            ],
        }
    )

    rep1 = store.ingest_turn(turn1, extractor)
    assert len(rep1.stored_ids) == 1

    rep2 = store.ingest_turn(turn2, extractor)
    assert len(rep2.stored_ids) == 1
    assert rep2.superseded_ids == rep1.stored_ids
    assert rep2.skipped_low_importance == 1
    assert rep2.blocked_secrets == 1

    active = store.get_active_memories()
    assert len(active) == 1
    assert "Tokio" in active[0].content
    assert all("sk-test" not in m.content for m in active)


def test_budgeted_memory_retrieval_and_validation() -> None:
    store = SelectiveMemoryStore(min_importance=0.5, chars_per_token=4)
    extractor = _StaticExtractor(
        {
            "prefs": [
                CandidateMemory("lang", "Prefers Python typing with pydantic", 0.9),
                CandidateMemory("editor", "Uses Neovim dark mode", 0.7),
            ]
        }
    )
    store.ingest_turn("prefs", extractor)
    hits = store.retrieve_memories("Python", max_tokens=20, top_k=2)
    assert len(hits) >= 1
    assert "Python" in hits[0].content
    assert sum(m.token_count for m in hits) <= 20

    with pytest.raises(ValueError):
        check_memgpt_pressure(-1, 100)
    with pytest.raises(ValueError):
        store.ingest_turn("   ", extractor)


@pytest.mark.live
def test_live_selective_memory_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live memory extractor")
    assert True
