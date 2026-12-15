"""Tests for #103 — Dynamic Toolset Filtering with RBAC-First and Token Budget."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_103_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolCatalogEntry = mod.ToolCatalogEntry
filter_toolset = mod.filter_toolset


class _DictScorer:
    def __init__(self, scores: dict[str, float]) -> None:
        self._scores = scores

    def score(self, query: str, tool: ToolCatalogEntry) -> float:
        return self._scores[tool.name]


def test_rbac_precedes_ranking_with_pinned_and_budget_matching_slide5() -> None:
    """Slide 5 sanity check: readonly user, budget=400 -> [search_docs(160), get_profile(150)] = 310t."""
    catalog = [
        ToolCatalogEntry("get_profile", "Show profile", 150, frozenset({"readonly", "admin"})),
        ToolCatalogEntry("delete_record", "Delete database record", 180, frozenset({"admin"})),
        ToolCatalogEntry("list_audit", "Audit log", 200, frozenset({"readonly", "admin"})),
        ToolCatalogEntry("search_docs", "KB lookup", 160, frozenset({"readonly", "admin"}), pinned=True),
    ]
    scorer = _DictScorer(
        {
            "get_profile": 0.91,
            "delete_record": 0.96,
            "list_audit": 0.65,
            "search_docs": 0.20,
        }
    )
    res = filter_toolset(
        "elimina este registro y muéstrame mi perfil",
        catalog,
        user_role="readonly",
        token_budget=400,
        scorer=scorer,
    )
    assert [t.name for t in res.selected_tools] == ["search_docs", "get_profile"]
    assert res.total_tokens == 310
    assert res.excluded_by_rbac == ("delete_record",)
    assert res.excluded_by_budget == ("list_audit",)


def test_disabled_tools_and_max_tools_cap_are_enforced() -> None:
    catalog = [
        ToolCatalogEntry("t1", "Alpha billing", 50, frozenset({"agent"})),
        ToolCatalogEntry("t2", "Alpha billing disabled", 50, frozenset({"agent"}), enabled=False),
        ToolCatalogEntry("t3", "Alpha billing backup", 50, frozenset({"agent"})),
        ToolCatalogEntry("t4", "Alpha billing extra", 50, frozenset({"agent"})),
    ]
    res = filter_toolset(
        "alpha billing", catalog, user_role="agent", token_budget=500, max_tools=2
    )
    assert len(res.selected_tools) == 2
    assert "t2" in res.excluded_by_rbac
    assert res.total_tokens == 100


def test_oversized_pinned_tools_and_invalid_args_raise_value_error() -> None:
    catalog = [
        ToolCatalogEntry("core1", "Core", 300, frozenset({"agent"}), pinned=True),
        ToolCatalogEntry("core2", "Core 2", 200, frozenset({"agent"}), pinned=True),
    ]
    with pytest.raises(ValueError):
        filter_toolset("q", catalog, user_role="agent", token_budget=400)
    with pytest.raises(ValueError):
        filter_toolset("  ", catalog, user_role="agent", token_budget=600)
    with pytest.raises(ValueError):
        filter_toolset("q", catalog, user_role="", token_budget=600)
    with pytest.raises(ValueError):
        filter_toolset("q", catalog, user_role="agent", token_budget=0)


@pytest.mark.live
def test_live_toolset_filtering_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live toolset filter test")
    assert True
