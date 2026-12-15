from __future__ import annotations

import re
import shlex
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

DEFAULT_ALLOWED_COMMANDS: frozenset[str] = frozenset({"ls", "cat", "head", "tail", "wc", "pwd", "echo", "find"})
_METACHAR_RE = re.compile(r"[;&|`$><\r\n\x00]")
_DANGEROUS_FLAGS = frozenset({"-exec", "-execdir", "-ok", "-okdir", "-delete"})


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

    def _check_confined_path(self, raw_arg: str) -> None:
        p = Path(raw_arg)
        if p.is_absolute():
            raise SandboxViolationError(f"Absolute path forbidden inside sandbox: {raw_arg!r}")
        resolved = (self.workspace_root / p).resolve()
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError as exc:
            raise SandboxViolationError(
                f"Path escapes sandbox root (traversal or external symlink): {raw_arg!r}"
            ) from exc

    def validate_command(self, command: str) -> list[str]:
        """Parse and strictly validate command allowlist, flags, and path confinement."""
        if not command or not command.strip():
            raise SandboxViolationError("Empty command is not allowed")
        if _METACHAR_RE.search(command):
            raise SandboxViolationError("Shell metacharacters (;|&`$>< or newlines) are forbidden")
        try:
            argv = shlex.split(command)
        except ValueError as exc:
            raise SandboxViolationError(f"Malformed quoted command: {exc}") from exc
        if not argv:
            raise SandboxViolationError("Empty command token stream")

        binary = argv[0]
        if "/" in binary or "\\" in binary:
            raise SandboxViolationError(f"Explicit executable paths are forbidden: {binary!r}")
        if binary not in self.allowed_commands:
            raise SandboxViolationError(f"Command {binary!r} is not in allowlist")

        expect_flag_val = False
        for token in argv[1:]:
            if token.startswith("-"):
                flag_name = token.split("=", 1)[0]
                if flag_name in _DANGEROUS_FLAGS:
                    raise SandboxViolationError(f"Dangerous flag {flag_name!r} forbidden")
                expect_flag_val = flag_name in {"-n", "-c", "-maxdepth", "-name"}
                continue
            if expect_flag_val:
                expect_flag_val = False
                if binary != "echo":
                    continue
            if binary != "echo":
                self._check_confined_path(token)
        return argv

    def run(
        self,
        command: str,
        *,
        timeout_seconds: float = 2.0,
        max_output_bytes: int = 4096,
    ) -> ShellExecutionResult:
        """Execute validated command with shell=False, stripped env, and bounded output."""
        if timeout_seconds <= 0 or max_output_bytes < 1:
            raise ValueError("timeout_seconds and max_output_bytes must be positive")
        argv = self.validate_command(command)
        clean_env = {"PATH": self.safe_path_env, "LC_ALL": "C"}

        proc = subprocess.run(
            argv,
            shell=False,
            cwd=self.workspace_root,
            env=clean_env,
            capture_output=True,
            timeout=timeout_seconds,
            check=False,
        )
        raw_out = proc.stdout
        raw_err = proc.stderr
        truncated = len(raw_out) > max_output_bytes or len(raw_err) > max_output_bytes
        return ShellExecutionResult(
            argv=argv,
            exit_code=proc.returncode,
            stdout=raw_out[:max_output_bytes].decode("utf-8", errors="replace"),
            stderr=raw_err[:max_output_bytes].decode("utf-8", errors="replace"),
            truncated=truncated,
        )
