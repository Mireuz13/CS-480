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

    async def _request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        frame: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            frame["params"] = params
        await self.transport.send(frame)

        while True:
            incoming = await self.transport.receive()
            if "id" not in incoming:
                self.server_notifications.append(incoming)
                continue
            if incoming["id"] != req_id:
                raise MCPRemoteError(
                    -32000,
                    f"Mismatched response id: expected {req_id}, got {incoming['id']}",
                )
            if "error" in incoming:
                err = incoming["error"]
                raise MCPRemoteError(int(err.get("code", -32000)), str(err.get("message", "Unknown error")))
            result = incoming.get("result")
            return result if isinstance(result, dict) else {}

    async def connect(self) -> dict[str, Any]:
        """Run initialize request/response followed by notifications/initialized."""
        init_res = await self._request(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": self.client_name, "version": self.client_version},
            },
        )
        await self.transport.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.connected = True
        return init_res

    async def discover_tools(self) -> list[MCPToolSpec]:
        """Paginate tools/list across cursors and cache discovered tool specifications."""
        if not self.connected:
            raise RuntimeError("Client must connect() before discover_tools()")

        self._tools.clear()
        cursor: str | None = None
        while True:
            params = {"cursor": cursor} if cursor is not None else None
            page = await self._request("tools/list", params)
            for raw in page.get("tools", []):
                spec = MCPToolSpec(
                    name=str(raw["name"]),
                    description=str(raw.get("description", "")),
                    input_schema=dict(raw.get("inputSchema", {})),
                )
                self._tools[spec.name] = spec
            cursor = page.get("nextCursor")
            if not cursor:
                break

        return [self._tools[name] for name in sorted(self._tools)]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolInvocationResult:
        """Validate arguments locally and execute tools/call matching response ID."""
        if not self.connected:
            raise RuntimeError("Client must connect() before call_tool()")
        if name not in self._tools:
            raise KeyError(f"Unknown tool {name!r}; run discover_tools() first")

        spec = self._tools[name]
        required = spec.input_schema.get("required", [])
        if isinstance(required, list):
            missing = [field for field in required if field not in arguments]
            if missing:
                raise ValueError(f"Missing required argument(s) for {name}: {', '.join(missing)}")

        res = await self._request("tools/call", {"name": name, "arguments": arguments})
        raw_content = list(res.get("content", []))
        texts = [
            str(item.get("text", ""))
            for item in raw_content
            if isinstance(item, dict) and item.get("type") == "text"
        ]
        return ToolInvocationResult(
            tool_name=name,
            text="\n".join(texts),
            is_error=bool(res.get("isError", False)),
            raw_content=raw_content,
        )
