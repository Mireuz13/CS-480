from __future__ import annotations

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
    raise NotImplementedError("Implement workspace confinement check.")


def compact_tool_output(output: str, *, max_lines: int = 24, tail_lines: int = 12) -> str:
    """Compact long terminal outputs keeping head, error lines, and tail."""
    raise NotImplementedError("Implement deterministic terminal output compaction.")


class CodingToolchain:
    """Minimal sharp coding primitives confined to workspace_root."""

    def __init__(self, workspace_root: Path, test_runner: TestRunner) -> None:
        self.workspace_root = workspace_root.resolve()
        self.test_runner = test_runner
        self.modified_files: list[str] = []

    def read_file(self, rel_path: str, *, start_line: int = 1, end_line: int | None = None) -> str:
        """Read numbered lines from a file inside the workspace."""
        raise NotImplementedError("Implement numbered line reader.")

    def write_file(self, rel_path: str, content: str) -> str:
        """Write full content to a workspace file and record modification."""
        raise NotImplementedError("Implement confined file writer.")

    def edit_file(
        self,
        rel_path: str,
        old_text: str,
        new_text: str,
        *,
        replace_all: bool = False,
    ) -> str:
        """Apply a surgical unique-anchor edit preserving line endings."""
        raise NotImplementedError("Implement surgical edit_file primitive.")

    def run_tests(self) -> CommandResult:
        """Run workspace verification checks."""
        raise NotImplementedError("Implement test execution wrapper.")


class SessionStore:
    """JSON persistence and context-compaction helper for coding sessions."""

    def __init__(self, session_path: Path) -> None:
        self.session_path = session_path

    def save(self, messages: list[SessionMessage], metadata: dict[str, Any] | None = None) -> None:
        """Persist session messages and metadata to disk."""
        raise NotImplementedError("Implement session serialization.")

    def load(self) -> tuple[list[SessionMessage], dict[str, Any]]:
        """Reload persisted session messages and metadata."""
        raise NotImplementedError("Implement session deserialization.")


def compact_conversation_history(
    messages: list[SessionMessage],
    *,
    max_messages: int = 10,
    keep_recent: int = 4,
) -> list[SessionMessage]:
    """Summarize older messages into a synthetic checkpoint while preserving system/recent state."""
    raise NotImplementedError("Implement bounded history compaction.")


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
        raise NotImplementedError("Implement Pi-style coding agent loop.")
