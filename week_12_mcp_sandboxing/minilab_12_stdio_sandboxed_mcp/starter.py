from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO


class SandboxSecurityError(PermissionError):
    """Raised when a command violates shell sandbox allowlist or confinement."""


@dataclass(frozen=True, slots=True)
class ToolResponse:
    """Normalized MCP client result returned by LocalStdioMCPClient.call_tool."""

    text: str
    is_error: bool


class WorkspaceSandboxRunner:
    """Confined command and read-only file executor restricted to workspace_root."""

    DEFAULT_COMMANDS: frozenset[str] = frozenset({"ls", "cat", "head", "tail", "wc", "pwd"})

    def __init__(
        self,
        workspace_root: Path,
        *,
        allowed_commands: Iterable[str] = DEFAULT_COMMANDS,
        max_output_bytes: int = 4096,
        timeout_seconds: float = 2.0,
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.allowed_commands = frozenset(allowed_commands)
        self.max_output_bytes = max_output_bytes
        self.timeout_seconds = timeout_seconds

    def run_command(self, command: str) -> tuple[int, str, str]:
        """Validate and run allowlisted command cleanly inside workspace_root."""
        raise NotImplementedError("Implement sandboxed shell runner.")

    def read_file(self, relative_path: str) -> str:
        """Read a UTF-8 file confined inside workspace_root."""
        raise NotImplementedError("Implement confined file reader.")


class SandboxedMCPServer:
    """Line-delimited JSON-RPC 2.0 MCP server exposing confined workspace tools."""

    def __init__(
        self,
        workspace_root: Path,
        *,
        allowed_commands: Iterable[str] = WorkspaceSandboxRunner.DEFAULT_COMMANDS,
        server_name: str = "cs480-sandboxed-mcp",
        version: str = "1.0.0",
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.server_name = server_name
        self.version = version
        self.runner = WorkspaceSandboxRunner(self.workspace_root, allowed_commands=allowed_commands)
        self.initialized = False

    def handle_payload(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Process one decoded JSON-RPC message; return None for notifications."""
        raise NotImplementedError("Implement MCP JSON-RPC handler over sandboxed tools.")

    def serve_forever(self, stdin: TextIO, stdout: TextIO, stderr: TextIO | None = None) -> int:
        """Serve NDJSON requests cleanly on stdout while routing diagnostics only to stderr."""
        raise NotImplementedError("Implement clean stdio loop.")


class LocalStdioMCPClient:
    """MCP client communicating over connected NDJSON text streams."""

    def __init__(self, to_server: TextIO, from_server: TextIO) -> None:
        self._to_server = to_server
        self._from_server = from_server
        self.connected = False
        self.tools: dict[str, dict[str, Any]] = {}
        self._next_id = 1

    def connect(self) -> dict[str, Any]:
        """Perform initialize + notifications/initialized handshake."""
        raise NotImplementedError("Implement stdio MCP client connect.")

    def list_tools(self) -> list[dict[str, Any]]:
        """Discover and cache tools from server."""
        raise NotImplementedError("Implement stdio MCP client tools/list.")

    def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolResponse:
        """Invoke a discovered MCP tool and return ToolResponse."""
        raise NotImplementedError("Implement stdio MCP client tools/call.")
