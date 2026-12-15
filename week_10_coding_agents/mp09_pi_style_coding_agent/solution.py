from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol


class WorkspaceSecurityError(ValueError):
    """Raised when a path escapes the configured workspace root."""


class SurgicalEditError(ValueError):
    """Raised when a surgical file edit is empty, missing, or ambiguous."""


@dataclass(frozen=True, slots=True)
class ToolAction:
    """Structured tool call requested by the coding model."""

    tool: Literal["read_file", "write_file", "edit_file", "run_tests", "finish"]
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CommandResult:
    """Result from executing tests or commands inside the workspace."""

    exit_code: int
    stdout: str
    stderr: str = ""


@dataclass(frozen=True, slots=True)
class SessionMessage:
    """Message tracked inside the coding agent session."""

    role: Literal["system", "user", "assistant", "tool"]
    content: str


@dataclass(frozen=True, slots=True)
class AgentRunResult:
    """Outcome of running the Pi-style coding agent to fix a workspace task."""

    status: Literal["completed", "max_steps", "error"]
    steps_taken: int
    verified: bool
    files_modified: list[str]
    final_summary: str
    messages: list[SessionMessage]


class CodingModel(Protocol):
    """Model deciding the next minimal tool action given compacted session messages."""

    def next_action(self, messages: list[SessionMessage], step: int) -> ToolAction:
        """Return one structured ToolAction for the current step."""
        ...


TestRunner = Callable[[Path], CommandResult]


def resolve_workspace_path(workspace_root: Path, relative_path: str) -> Path:
    """Resolve relative_path safely inside workspace_root or raise WorkspaceSecurityError."""
    if not relative_path or not relative_path.strip():
        raise WorkspaceSecurityError("Path must not be empty")
    candidate = Path(relative_path)
    if candidate.is_absolute():
        raise WorkspaceSecurityError(f"Absolute paths are forbidden: {relative_path!r}")
    root = workspace_root.resolve()
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise WorkspaceSecurityError(f"Path escapes workspace root: {relative_path!r}") from exc
    return resolved


def compact_tool_output(output: str, *, max_lines: int = 24, tail_lines: int = 12) -> str:
    """Compact long terminal outputs keeping head, error lines, and tail."""
    lines = output.splitlines()
    if len(lines) <= max_lines:
        return output
    head_count = max(1, max_lines - tail_lines - 1)
    head = lines[:head_count]
    tail = lines[-tail_lines:] if tail_lines > 0 else []
    middle = lines[head_count : len(lines) - len(tail)]
    important = [
        line
        for line in middle
        if any(k in line for k in ("FAILED", "AssertionError", "Error:", "Exception:", "E   "))
    ]
    omitted = len(middle) - len(important)
    parts = list(head)
    if omitted > 0:
        parts.append(f"... [{omitted} lines compacted] ...")
    parts.extend(important[:4])
    parts.extend(tail)
    return "\n".join(parts)


class CodingToolchain:
    """Minimal sharp coding primitives confined to workspace_root."""

    def __init__(self, workspace_root: Path, test_runner: TestRunner) -> None:
        self.workspace_root = workspace_root.resolve()
        self.test_runner = test_runner
        self.modified_files: list[str] = []

    def _record_modified(self, rel_path: str) -> None:
        norm = str(Path(rel_path))
        if norm not in self.modified_files:
            self.modified_files.append(norm)

    def read_file(self, rel_path: str, *, start_line: int = 1, end_line: int | None = None) -> str:
        """Read numbered lines from a file inside the workspace."""
        path = resolve_workspace_path(self.workspace_root, rel_path)
        if not path.exists():
            raise FileNotFoundError(rel_path)
        if start_line < 1:
            raise ValueError("start_line must be >= 1")
        lines = path.read_text(encoding="utf-8").splitlines()
        upper = len(lines) if end_line is None else min(len(lines), end_line)
        slice_lines = lines[start_line - 1 : upper]
        return "\n".join(f"{start_line + i}: {text}" for i, text in enumerate(slice_lines))

    def write_file(self, rel_path: str, content: str) -> str:
        """Write full content to a workspace file and record modification."""
        path = resolve_workspace_path(self.workspace_root, rel_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
        self._record_modified(rel_path)
        return f"Wrote {len(content)} chars to {rel_path}"

    def edit_file(
        self,
        rel_path: str,
        old_text: str,
        new_text: str,
        *,
        replace_all: bool = False,
    ) -> str:
        """Apply a surgical unique-anchor edit preserving line endings."""
        if not old_text:
            raise SurgicalEditError("old_text must not be empty")
        path = resolve_workspace_path(self.workspace_root, rel_path)
        if not path.exists():
            raise FileNotFoundError(rel_path)
        raw = path.read_bytes().decode("utf-8")
        eol = "\r\n" if "\r\n" in raw else "\n"
        norm_raw = raw.replace("\r\n", "\n")
        norm_old = old_text.replace("\r\n", "\n")
        norm_new = new_text.replace("\r\n", "\n")

        count = norm_raw.count(norm_old)
        if count == 0:
            raise SurgicalEditError(f"old_text not found in {rel_path}")
        if count > 1 and not replace_all:
            raise SurgicalEditError(f"Ambiguous old_text in {rel_path}: {count} matches")

        updated_lf = norm_raw.replace(norm_old, norm_new)
        restored = updated_lf.replace("\n", eol) if eol == "\r\n" else updated_lf
        path.write_bytes(restored.encode("utf-8"))
        self._record_modified(rel_path)
        return f"Edited {rel_path} ({count} replacement{'s' if count != 1 else ''})"

    def run_tests(self) -> CommandResult:
        """Run workspace verification checks."""
        return self.test_runner(self.workspace_root)


class SessionStore:
    """JSON persistence and context-compaction helper for coding sessions."""

    def __init__(self, session_path: Path) -> None:
        self.session_path = session_path

    def save(self, messages: list[SessionMessage], metadata: dict[str, Any] | None = None) -> None:
        """Persist session messages and metadata to disk."""
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "metadata": metadata or {},
        }
        self.session_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load(self) -> tuple[list[SessionMessage], dict[str, Any]]:
        """Reload persisted session messages and metadata."""
        if not self.session_path.exists():
            return ([], {})
        payload = json.loads(self.session_path.read_text(encoding="utf-8"))
        msgs = [
            SessionMessage(role=item["role"], content=item["content"])
            for item in payload.get("messages", [])
        ]
        return (msgs, dict(payload.get("metadata", {})))


def compact_conversation_history(
    messages: list[SessionMessage],
    *,
    max_messages: int = 10,
    keep_recent: int = 4,
) -> list[SessionMessage]:
    """Summarize older messages into a synthetic checkpoint while preserving system/recent state."""
    if len(messages) <= max_messages:
        return list(messages)
    head = [m for m in messages[:2] if m.role in {"system", "user"}]
    tail = messages[-keep_recent:] if keep_recent > 0 else []
    head_count = len(head)
    tail_count = len(tail)
    middle = messages[head_count : len(messages) - tail_count]
    if not middle:
        return list(messages)
    bullet_lines = [f"- [{m.role}] {m.content.splitlines()[0][:100]}" for m in middle[:6]]
    if len(middle) > 6:
        bullet_lines.append(f"- ... ({len(middle) - 6} earlier steps omitted)")
    summary = SessionMessage(
        role="system",
        content="COMPACTED_HISTORY:\n" + "\n".join(bullet_lines),
    )
    return [*head, summary, *tail]


class PiCodingAgent:
    """Verification-gated Pi-style coding agent."""

    def __init__(
        self,
        toolchain: CodingToolchain,
        model: CodingModel,
        *,
        max_steps: int = 12,
        max_context_messages: int = 10,
        session_store: SessionStore | None = None,
    ) -> None:
        self.toolchain = toolchain
        self.model = model
        self.max_steps = max_steps
        self.max_context_messages = max_context_messages
        self.session_store = session_store

    def run_task(self, task_description: str) -> AgentRunResult:
        """Execute read/edit/verify loop until tests pass on claimed finish or max_steps."""
        if self.max_steps < 1:
            raise ValueError("max_steps must be positive")
        messages: list[SessionMessage] = [
            SessionMessage(role="system", content="Pi-style minimal coding agent. Verify tests before finishing."),
            SessionMessage(role="user", content=task_description),
        ]

        last_tests_passed = False
        for step in range(1, self.max_steps + 1):
            view = compact_conversation_history(messages, max_messages=self.max_context_messages)
            action = self.model.next_action(view, step)
            messages.append(
                SessionMessage(role="assistant", content=f"tool={action.tool} args={action.args}")
            )

            if action.tool == "finish":
                verification = self.toolchain.run_tests()
                if verification.exit_code == 0:
                    last_tests_passed = True
                    summary = str(action.args.get("summary", "Task completed and verified."))
                    messages.append(SessionMessage(role="tool", content="VERIFIED PASS"))
                    if self.session_store is not None:
                        self.session_store.save(messages, {"status": "completed", "steps": step})
                    return AgentRunResult(
                        status="completed",
                        steps_taken=step,
                        verified=True,
                        files_modified=list(self.toolchain.modified_files),
                        final_summary=summary,
                        messages=messages,
                    )
                last_tests_passed = False
                compacted = compact_tool_output(f"{verification.stdout}\n{verification.stderr}".strip())
                messages.append(
                    SessionMessage(
                        role="tool",
                        content=f"FINISH REJECTED (exit={verification.exit_code}):\n{compacted}",
                    )
                )
                continue

            try:
                if action.tool == "read_file":
                    out = self.toolchain.read_file(
                        str(action.args["path"]),
                        start_line=int(action.args.get("start_line", 1)),
                        end_line=action.args.get("end_line"),
                    )
                elif action.tool == "write_file":
                    out = self.toolchain.write_file(str(action.args["path"]), str(action.args["content"]))
                    last_tests_passed = False
                elif action.tool == "edit_file":
                    out = self.toolchain.edit_file(
                        str(action.args["path"]),
                        str(action.args["old_text"]),
                        str(action.args["new_text"]),
                        replace_all=bool(action.args.get("replace_all", False)),
                    )
                    last_tests_passed = False
                elif action.tool == "run_tests":
                    res = self.toolchain.run_tests()
                    last_tests_passed = res.exit_code == 0
                    out = f"exit={res.exit_code}\n{compact_tool_output((res.stdout + chr(10) + res.stderr).strip())}"
                else:
                    raise ValueError(f"Unsupported tool: {action.tool}")
            except (WorkspaceSecurityError, SurgicalEditError, FileNotFoundError, KeyError, ValueError) as exc:
                out = f"TOOL_ERROR ({type(exc).__name__}): {exc}"

            messages.append(SessionMessage(role="tool", content=out))
            if self.session_store is not None:
                self.session_store.save(messages, {"status": "in_progress", "steps": step})

        if self.session_store is not None:
            self.session_store.save(messages, {"status": "max_steps", "steps": self.max_steps})
        return AgentRunResult(
            status="max_steps",
            steps_taken=self.max_steps,
            verified=last_tests_passed,
            files_modified=list(self.toolchain.modified_files),
            final_summary="Stopped after exhausting max_steps.",
            messages=messages,
        )
