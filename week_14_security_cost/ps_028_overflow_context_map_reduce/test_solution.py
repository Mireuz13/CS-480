from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps028_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
chunk_with_token_budget = mod.chunk_with_token_budget
map_reduce_long_context = mod.map_reduce_long_context


class StrictWindowMockModel:
    def __init__(self, limit: int = 40) -> None:
        self.limit = limit
        self.calls: list[str] = []

    def complete(self, prompt: str) -> str:
        toks = len(prompt.split())
        if toks > self.limit:
            raise ValueError(f"ContextLengthExceeded: {toks} > {self.limit}")
        self.calls.append(prompt)
        data = prompt.split("DATA:", 1)[-1]
        if prompt.startswith("MAP"):
            hits = [w for w in data.split() if w.startswith("ERR_")]
            return " ".join(hits) if hits else "NO_FINDINGS"
        # REDUCE merges ERR_ codes cleanly
        errs = sorted({w.strip(";") for w in data.split() if w.strip(";").startswith("ERR_")})
        return "MERGED:" + ",".join(errs)


def test_map_reduce_processes_tail_evidence_without_exceeding_window() -> None:
    filler = " ".join(f"ok_{i}" for i in range(180))
    doc = f"ERR_ALPHA {filler} ERR_MID {filler} ERR_OMEGA"
    client = StrictWindowMockModel(limit=40)

    res = map_reduce_long_context(
        doc,
        "Find ERR codes",
        client,
        max_context_tokens=40,
        prompt_overhead_tokens=8,
    )
    assert res.max_prompt_tokens_seen <= 40
    assert res.chunks_processed >= 8
    assert res.map_hits == 3
    assert res.final_answer == "MERGED:ERR_ALPHA,ERR_MID,ERR_OMEGA"


def test_hierarchical_tree_reduce_handles_many_map_hits() -> None:
    # Force 20 map chunks all producing hits so a single flat reduce would overflow window=30!
    doc = " ".join(f"ERR_{i:02d} filler1 filler2 filler3" for i in range(25))
    client = StrictWindowMockModel(limit=30)
    res = map_reduce_long_context(doc, "List errors", client, max_context_tokens=30, prompt_overhead_tokens=6)
    assert res.max_prompt_tokens_seen <= 30
    assert res.reduce_levels >= 2
    assert res.final_answer.startswith("MERGED:")


def test_chunker_bounds_and_validation() -> None:
    chunks = chunk_with_token_budget("a b c d e f g", 4, overlap_tokens=1)
    assert chunks == ["a b c d", "d e f g"]
    with pytest.raises(ValueError):
        chunk_with_token_budget("a b", 3, overlap_tokens=3)


@pytest.mark.live
def test_live_overflow_map_reduce_requires_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set for live map-reduce test")
