"""Tests for #54 — Confine File Tools Safely Inside Workspace Root."""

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
    module_name = f"ps_054_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
WorkspaceEscapeError = mod.WorkspaceEscapeError
resolve_workspace_path = mod.resolve_workspace_path
workspace_read_text = mod.workspace_read_text
workspace_write_text = mod.workspace_write_text
workspace_list_files = mod.workspace_list_files


def test_allows_normalized_in_workspace_read_write_and_list(tmp_path: Path) -> None:
    ws = tmp_path / "work"
    ws.mkdir()
    written = workspace_write_text(ws, "notes/../notes/todo.md", "- fix agent")
    assert written == (ws / "notes" / "todo.md").resolve()
    assert workspace_read_text(ws, "notes/../notes/todo.md") == "- fix agent"
    assert workspace_list_files(ws) == ["notes/todo.md"]


def test_blocks_parent_traversal_sibling_prefix_and_absolute_paths(tmp_path: Path) -> None:
    ws = tmp_path / "work"
    ws.mkdir()
    sibling = tmp_path / "work_secret"
    sibling.mkdir()
    (sibling / "keys.env").write_text("SECRET=123", encoding="utf-8")

    with pytest.raises(WorkspaceEscapeError):
        workspace_read_text(ws, "../work_secret/keys.env")
    with pytest.raises(WorkspaceEscapeError):
        workspace_read_text(ws, str(sibling / "keys.env"))
    with pytest.raises(WorkspaceEscapeError):
        workspace_write_text(ws, ".", "overwrite root")
    with pytest.raises(WorkspaceEscapeError):
        resolve_workspace_path(ws, "a.txt\x00.png")


def test_blocks_symlink_escape_both_direct_and_in_listing(tmp_path: Path) -> None:
    ws = tmp_path / "work"
    ws.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("top secret", encoding="utf-8")
    (ws / "safe.txt").write_text("hello", encoding="utf-8")
    (ws / "link_to_outside").symlink_to(outside)

    with pytest.raises(WorkspaceEscapeError):
        workspace_read_text(ws, "link_to_outside")
    with pytest.raises(WorkspaceEscapeError):
        workspace_write_text(ws, "link_to_outside", "pwned")
    assert workspace_list_files(ws) == ["safe.txt"]


def test_empty_path_raises_value_error(tmp_path: Path) -> None:
    ws = tmp_path / "work"
    ws.mkdir()
    with pytest.raises(ValueError):
        resolve_workspace_path(ws, "   ")
