"""Tests for #57 — Human-in-the-Loop (HITL) Approval Gate."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_057_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolActionSpec = mod.ToolActionSpec
HITLToolRequest = mod.HITLToolRequest
HITLModelTurn = mod.HITLModelTurn
ApprovalDecision = mod.ApprovalDecision
canonical_args_digest = mod.canonical_args_digest
run_hitl_agent_loop = mod.run_hitl_agent_loop


class _ScriptedHITLModel:
    def __init__(self, turns: list[HITLModelTurn]) -> None:
        self._turns = turns
        self.idx = 0

    def next_turn(self, prompt: str, history: Sequence[str]) -> HITLModelTurn:
        t = self._turns[min(self.idx, len(self._turns) - 1)]
        self.idx += 1
        return t


class _ArgBoundApprover:
    """Approves ONLY exact pre-authorized (tool_name, args_digest) pairs."""

    def __init__(self, allowed_digests: set[str]) -> None:
        self._allowed = allowed_digests
        self.prompts_seen: list[tuple[str, str]] = []

    def confirm(
        self, tool_name: str, arguments: Mapping[str, Any], args_digest: str
    ) -> ApprovalDecision:
        self.prompts_seen.append((tool_name, args_digest))
        if args_digest in self._allowed:
            self._allowed.remove(args_digest)  # single-use approval token
            return ApprovalDecision(True, "confirmed")
        return ApprovalDecision(False, "Path not authorized by operator.")


def test_blocks_denied_delete_and_allows_pivoting_to_safe_alternative() -> None:
    fs = {"prod/db.sqlite": "critical", "tmp/old.log": "stale"}
    safe_digest = canonical_args_digest("delete_file", {"path": "tmp/old.log"})
    approver = _ArgBoundApprover({safe_digest})

    def list_files(args: Mapping[str, Any]) -> list[str]:
        return sorted(fs.keys())

    def delete_file(args: Mapping[str, Any]) -> str:
        path = str(args["path"])
        del fs[path]
        return f"deleted {path}"

    tools = {
        "list_files": ToolActionSpec("list_files", False, list_files),
        "delete_file": ToolActionSpec("delete_file", True, delete_file),
    }
    model = _ScriptedHITLModel(
        [
            HITLModelTurn("tool", HITLToolRequest("c1", "list_files", {})),
            # Agent tries deleting prod file first -> MUST BE BLOCKED!
            HITLModelTurn("tool", HITLToolRequest("c2", "delete_file", {"path": "prod/db.sqlite"})),
            # Agent pivots cleanly to approved temp log cleanup
            HITLModelTurn("tool", HITLToolRequest("c3", "delete_file", {"path": "tmp/old.log"})),
            # Trying same approved call again is blocked because one-shot token consumed!
            HITLModelTurn("tool", HITLToolRequest("c4", "delete_file", {"path": "tmp/old.log"})),
            HITLModelTurn("final", answer="Cleaned tmp/old.log while keeping prod/db.sqlite intact."),
        ]
    )
    res = run_hitl_agent_loop("Clean logs", model, tools, approver, max_steps=6)
    assert res.completed is True
    assert "prod/db.sqlite" in fs
    assert "tmp/old.log" not in fs
    assert res.executed_calls == ("c1", "c3")
    assert res.denied_calls == ("c2", "c4")
    # list_files did not trigger approval prompt; only the 3 destructive calls did
    assert len(approver.prompts_seen) == 3


def test_validation_guards() -> None:
    approver = _ArgBoundApprover(set())
    model = _ScriptedHITLModel([])
    with pytest.raises(ValueError):
        run_hitl_agent_loop("  ", model, {}, approver)
    with pytest.raises(ValueError):
        run_hitl_agent_loop("ok", model, {}, approver, max_steps=0)
