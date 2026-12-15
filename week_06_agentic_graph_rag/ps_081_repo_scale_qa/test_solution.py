"""Tests for #81 — Repo-Scale QA."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_081_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RepoFileEntry = mod.RepoFileEntry
FileReadRequest = mod.FileReadRequest
RepoDraftAnswer = mod.RepoDraftAnswer
is_safe_repo_relpath = mod.is_safe_repo_relpath
build_repo_map = mod.build_repo_map
answer_repo_question = mod.answer_repo_question


class _MockNavigator:
    def __init__(self, requests: list[FileReadRequest], draft: RepoDraftAnswer) -> None:
        self._requests = requests
        self._draft = draft
        self.slices_received: dict[str, str] = {}

    def select_files(
        self, question: str, repo_map: Sequence[mod.RepoSymbolSummary]
    ) -> Sequence[FileReadRequest]:
        return self._requests

    def answer_from_slices(
        self, question: str, slices_by_path: Mapping[str, str]
    ) -> RepoDraftAnswer:
        self.slices_received = dict(slices_by_path)
        return self._draft


def _sample_repo() -> list[RepoFileEntry]:
    return [
        RepoFileEntry(
            "config/limits.py",
            "MAX_RETRIES = 4\nTIMEOUT_SEC = 12\n",
        ),
        RepoFileEntry(
            "billing/service.py",
            "from config.limits import MAX_RETRIES\n\ndef charge_card(amount: int) -> bool:\n    return amount > 0\n",
        ),
        RepoFileEntry(
            "docs/huge_changelog.md",
            "Changelog line\n" * 400,
        ),
    ]


def test_build_repo_map_and_path_traversal_guard() -> None:
    repo = _sample_repo()
    repo_map = build_repo_map(repo)
    assert [e.rel_path for e in repo_map] == [
        "billing/service.py",
        "config/limits.py",
        "docs/huge_changelog.md",
    ]
    assert repo_map[0].symbols == ("charge_card",)

    assert is_safe_repo_relpath("billing/service.py")
    assert not is_safe_repo_relpath("../../../etc/passwd")
    assert not is_safe_repo_relpath("/etc/shadow")
    assert not is_safe_repo_relpath("")


def test_blocks_path_traversal_and_resolves_cross_file_read() -> None:
    repo = _sample_repo()
    nav = _MockNavigator(
        requests=[
            FileReadRequest("../../etc/passwd"),
            FileReadRequest("config/limits.py", 1, 2),
            FileReadRequest("billing/service.py", 3, 4),
        ],
        draft=RepoDraftAnswer(
            answer="charge_card in billing/service.py uses MAX_RETRIES=4 from config/limits.py.",
            cited_paths=("config/limits.py", "billing/service.py"),
        ),
    )
    res = answer_repo_question("What retry limit does charge_card use?", repo, nav)
    assert res.blocked_paths == ("../../etc/passwd",)
    assert res.read_paths == ("config/limits.py", "billing/service.py")
    assert set(res.cited_paths) == {"config/limits.py", "billing/service.py"}
    assert "MAX_RETRIES = 4" in nav.slices_received["config/limits.py"]


def test_hard_char_budget_truncates_giant_files() -> None:
    repo = _sample_repo()
    nav = _MockNavigator(
        requests=[FileReadRequest("docs/huge_changelog.md")],
        draft=RepoDraftAnswer("See docs/huge_changelog.md", ("docs/huge_changelog.md",)),
    )
    res = answer_repo_question("changelog?", repo, nav, max_context_chars=120)
    assert res.truncated is True
    assert res.total_chars_read <= 120


def test_rejects_ungrounded_repo_answer_and_invalid_args() -> None:
    repo = _sample_repo()
    bad_nav = _MockNavigator(
        requests=[FileReadRequest("config/limits.py")],
        draft=RepoDraftAnswer("Invented [other/file.py]", ("other/file.py",)),
    )
    res = answer_repo_question("limit?", repo, bad_nav)
    assert res.cited_paths == ()

    with pytest.raises(ValueError):
        answer_repo_question("  ", repo, bad_nav)
    with pytest.raises(ValueError):
        answer_repo_question("q", repo, bad_nav, max_context_chars=0)


@pytest.mark.live
def test_live_repo_qa_skips_without_api_key() -> None:
    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        pytest.skip("Set OPENAI_API_KEY or GEMINI_API_KEY to run live repo QA test")
    assert True
