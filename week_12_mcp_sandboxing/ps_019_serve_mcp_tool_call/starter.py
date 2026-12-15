from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TextIO


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Registered MCP tool specification and execution handler."""

    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], Any]


class MCPToolServer:
    """Stdio-friendly JSON-RPC 2.0 MCP server serving tools/list and tools/call."""

    def __init__(self, server_name: str = "cs480-mcp", version: str = "1.0.0") -> None:
        self.server_name = server_name
        self.version = version
        self._tools: dict[str, ToolDefinition] = {}

    def register_tool(self, tool: ToolDefinition) -> None:
        """Register or replace a named tool definition."""
        raise NotImplementedError("Implement tool registration.")

    def handle_message(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        """Dispatch one decoded JSON-RPC message and return response dict or None."""
        raise NotImplementedError("Implement MCP JSON-RPC dispatcher for tools/list and tools/call.")

    def serve_stdio(self, stdin: TextIO, stdout: TextIO) -> int:
        """Read JSON-RPC lines from stdin and write non-null responses to stdout."""
        raise NotImplementedError("Implement clean line-delimited stdio loop.")
