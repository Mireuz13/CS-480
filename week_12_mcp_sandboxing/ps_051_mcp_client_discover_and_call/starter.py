from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class MCPRemoteError(RuntimeError):
    """Raised when an MCP server returns a JSON-RPC protocol error payload."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(f"JSON-RPC error {code}: {message}")
        self.code = code


@dataclass(frozen=True, slots=True)
class MCPToolSpec:
    """Tool metadata discovered from tools/list."""

    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolInvocationResult:
    """Normalized outcome of calling a remote MCP tool."""

    tool_name: str
    text: str
    is_error: bool
    raw_content: list[dict[str, Any]]


class AsyncMCPTransport(Protocol):
    """Async line-level JSON-RPC transport between client and server."""

    async def send(self, payload: dict[str, Any]) -> None:
        """Send one JSON-RPC request or notification."""
        ...

    async def receive(self) -> dict[str, Any]:
        """Receive the next incoming JSON-RPC response or notification."""
        ...


class MCPClient:
    """Stateful MCP client supporting handshake, paginated discovery, and tool calls."""

    def __init__(
        self,
        transport: AsyncMCPTransport,
        *,
        client_name: str = "cs480-client",
        client_version: str = "1.0.0",
    ) -> None:
        self.transport = transport
        self.client_name = client_name
        self.client_version = client_version
        self.connected = False
        self.server_notifications: list[dict[str, Any]] = []
        self._tools: dict[str, MCPToolSpec] = {}
        self._next_id = 1

    async def connect(self) -> dict[str, Any]:
        """Run initialize request/response followed by notifications/initialized."""
        raise NotImplementedError("Implement MCP client handshake sequence.")

    async def discover_tools(self) -> list[MCPToolSpec]:
        """Paginate tools/list across cursors and cache discovered tool specifications."""
        raise NotImplementedError("Implement paginated tools/list discovery.")

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolInvocationResult:
        """Validate arguments locally and execute tools/call matching response ID."""
        raise NotImplementedError("Implement schema-validated tools/call invocation.")
