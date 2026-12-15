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
    module_name = f"cs480_mp09_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
WorkspaceSecurityError = mod.WorkspaceSecurityError
SurgicalEditError = mod.SurgicalEditError
ToolAction = mod.ToolAction
CommandResult = mod.CommandResult
SessionMessage = mod.SessionMessage
CodingToolchain = mod.CodingToolchain
SessionStore = mod.SessionStore
PiCodingAgent = mod.PiCodingAgent
resolve_workspace_path = mod.resolve_workspace_path
compact_tool_output = mod.compact_tool_output
compact_conversation_history = mod.compact_conversation_history


def test_workspace_confinement_blocks_traversal_and_absolute_paths(tmp_path: Path) -> None:
    inside = resolve_workspace_path(tmp_path, "src/app.py")
    assert inside == (tmp_path / "src" / "app.py").resolve()
    with pytest.raises(WorkspaceSecurityError):
        resolve_workspace_path(tmp_path, "../etc/passwd")
    with pytest.raises(WorkspaceSecurityError):
        resolve_workspace_path(tmp_path, "/etc/passwd")
    with pytest.raises(WorkspaceSecurityError):
        resolve_workspace_path(tmp_path, "")


def test_read_file_returns_numbered_slice(tmp_path: Path) -> None:
    target = tmp_path / "calc.py"
    target.write_text("line1\nline2\nline3\nline4\n", encoding="utf-8")
    tc = CodingToolchain(tmp_path, lambda _ws: CommandResult(0, "ok"))
    chunk = tc.read_file("calc.py", start_line=2, end_line=3)
    assert chunk == "2: line2\n3: line3"


def test_edit_file_enforces_uniqueness_and_preserves_crlf(tmp_path: Path) -> None:
    target = tmp_path / "win.py"
    target.write_bytes(b"def a():\r\n    return 1\r\n\r\ndef b():\r\n    return 2\r\n")
    tc = CodingToolchain(tmp_path, lambda _ws: CommandResult(0, "ok"))
    tc.edit_file("win.py", "def a():\n    return 1", "def a():\n    return 99")
    assert target.read_bytes() == b"def a():\r\n    return 99\r\n\r\ndef b():\r\n    return 2\r\n"


def test_edit_file_rejects_ambiguous_or_missing(tmp_path: Path) -> None:
    target = tmp_path / "dup.py"
    target.write_text("x = foo()\ny = foo()\n", encoding="utf-8")
    tc = CodingToolchain(tmp_path, lambda _ws: CommandResult(0, "ok"))
    with pytest.raises(SurgicalEditError):
        tc.edit_file("dup.py", "foo()", "bar()")
    with pytest.raises(SurgicalEditError):
        tc.edit_file("dup.py", "missing()", "bar()")
    with pytest.raises(SurgicalEditError):
        tc.edit_file("dup.py", "", "bar()")


def test_compact_tool_output_keeps_error_lines_and_bounds_length() -> None:
    lines = [f"INFO line {i}" for i in range(60)]
    lines[30] = "FAILED tests/test_math.py::test_sum - AssertionError: 3 != 5"
    compacted = compact_tool_output("\n".join(lines), max_lines=16, tail_lines=6)
    out_lines = compacted.splitlines()
    assert len(out_lines) <= 20
    assert "lines compacted" in compacted
    assert "AssertionError: 3 != 5" in compacted


def test_conversation_history_compaction_keeps_head_and_recent() -> None:
    msgs = [SessionMessage("system", "sys"), SessionMessage("user", "fix bug")]
    msgs.extend(SessionMessage("assistant", f"step {i}") for i in range(12))
    compacted = compact_conversation_history(msgs, max_messages=8, keep_recent=3)
    assert len(compacted) == 6
    assert compacted[0].role == "system"
    assert compacted[2].content.startswith("COMPACTED_HISTORY:")
    assert [m.content for m in compacted[-3:]] == ["step 9", "step 10", "step 11"]


def test_session_store_roundtrip(tmp_path: Path) -> None:
    store = SessionStore(tmp_path / ".pi" / "session.json")
    msgs = [SessionMessage("user", "hello"), SessionMessage("assistant", "done")]
    store.save(msgs, {"steps": 1})
    loaded_msgs, meta = store.load()
    assert loaded_msgs == msgs
    assert meta == {"steps": 1}


def test_pi_agent_rejects_premature_finish_and_recovers_after_edit(tmp_path: Path) -> None:
    (tmp_path / "bug.py").write_text("def add(a: int, b: int) -> int:\n    return a - b\n", encoding="utf-8")

    def runner(ws: Path):
        code = (ws / "bug.py").read_text(encoding="utf-8")
        if "return a + b" in code:
            return CommandResult(exit_code=0, stdout="1 passed")
        return CommandResult(exit_code=1, stdout="FAILED test_add\nAssertionError: expected 5 got -1")

    class RepairModel:
        def __init__(self) -> None:
            self.seen_message_counts: list[int] = []

        def next_action(self, messages, step: int):
            self.seen_message_counts.append(len(messages))
            if step == 1:
                return ToolAction("read_file", {"path": "bug.py"})
            if step == 2:
                # Try premature finish while bug unfixed -> must be rejected!
                return ToolAction("finish", {"summary": "Looks good already"})
            if step == 3:
                return ToolAction("edit_file", {
                    "path": "bug.py",
                    "old_text": "    return a - b",
                    "new_text": "    return a + b",
                })
            if step == 4:
                return ToolAction("run_tests")
            return ToolAction("finish", {"summary": "Fixed subtraction operator to addition"})

    store = SessionStore(tmp_path / "session.json")
    tc = CodingToolchain(tmp_path, runner)
    model = RepairModel()
    agent = PiCodingAgent(tc, model, max_steps=8, max_context_messages=6, session_store=store)
    res = agent.run_task("Fix add() in bug.py")

    assert res.status == "completed"
    assert res.verified is True
    assert res.steps_taken == 5
    assert res.files_modified == ["bug.py"]
    assert any("FINISH REJECTED" in m.content for m in res.messages)
    assert all(c <= 7 for c in model.seen_message_counts)
    loaded_msgs, meta = store.load()
    assert meta["status"] == "completed"
    assert len(loaded_msgs) == len(res.messages)


def test_pi_agent_handles_tool_errors_and_hits_max_steps_safely(tmp_path: Path) -> None:
    tc = CodingToolchain(tmp_path, lambda _ws: CommandResult(1, "still broken"))

    class BadActionModel:
        def next_action(self, messages, step: int):
            if step == 1:
                return ToolAction("read_file", {"path": "../../secrets.txt"})
            return ToolAction("run_tests")

    agent = PiCodingAgent(tc, BadActionModel(), max_steps=3)
    res = agent.run_task("Impossible fix")
    assert res.status == "max_steps"
    assert res.verified is False
    assert any("TOOL_ERROR (WorkspaceSecurityError)" in m.content for m in res.messages)


def test_toolchain_write_file_tracks_modifications(tmp_path: Path) -> None:
    tc = CodingToolchain(tmp_path, lambda _ws: CommandResult(0, "ok"))
    tc.write_file("pkg/new_mod.py", "VALUE = 1\n")
    tc.write_file("pkg/new_mod.py", "VALUE = 2\n")
    assert (tmp_path / "pkg" / "new_mod.py").read_text(encoding="utf-8") == "VALUE = 2\n"
    assert tc.modified_files == ["pkg/new_mod.py"]


def test_edit_file_replace_all_flag(tmp_path: Path) -> None:
    target = tmp_path / "rename.py"
    target.write_text("a = old_fn()\nb = old_fn()\n", encoding="utf-8")
    tc = CodingToolchain(tmp_path, lambda _ws: CommandResult(0, "ok"))
    out = tc.edit_file("rename.py", "old_fn", "new_fn", replace_all=True)
    assert "2 replacements" in out
    assert target.read_text(encoding="utf-8") == "a = new_fn()\nb = new_fn()\n"


def test_agent_rejects_nonpositive_max_steps(tmp_path: Path) -> None:
    tc = CodingToolchain(tmp_path, lambda _ws: CommandResult(0, "ok"))

    class DummyModel:
        def next_action(self, messages, step: int):
            return ToolAction("finish")

    with pytest.raises(ValueError):
        PiCodingAgent(tc, DummyModel(), max_steps=0).run_task("noop")
