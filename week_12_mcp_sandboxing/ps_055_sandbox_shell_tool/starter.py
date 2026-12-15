from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

DEFAULT_ALLOWED_COMMANDS: frozenset[str] = frozenset({"ls", "cat", "head", "tail", "wc", "pwd", "echo", "find"})


class SandboxViolationError(PermissionError):
    """Raised when a shell command violates allowlist, syntax, or path confinement rules."""


@dataclass(frozen=True, slots=True)
class ShellExecutionResult:
    """Outcome of executing a validated sandboxed command."""

    argv: list[str]
    exit_code: int
    stdout: str
    stderr: str
    truncated: bool


class SandboxedShell:
    """Allowlist-based, shell=False confined command runner."""

    def __init__(
        self,
        workspace_root: Path,
        *,
        allowed_commands: Iterable[str] = DEFAULT_ALLOWED_COMMANDS,
        safe_path_env: str = "/usr/local/bin:/usr/bin:/bin",
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.allowed_commands = frozenset(allowed_commands)
        self.safe_path_env = safe_path_env

    def validate_command(self, command: str) -> list[str]:
        """Parse and strictly validate command allowlist, flags, and path confinement."""
        raise NotImplementedError("Implement allowlist, metacharacter block, and symlink-safe path check.")

    def run(
        self,
        command: str,
        *,
        timeout_seconds: float = 2.0,
        max_output_bytes: int = 4096,
    ) -> ShellExecutionResult:
        """Execute validated command with shell=False, stripped env, and bounded output."""
        raise NotImplementedError("Implement safe subprocess execution with sanitized environment.")
