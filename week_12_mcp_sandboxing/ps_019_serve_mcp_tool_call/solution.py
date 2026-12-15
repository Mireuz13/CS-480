from __future__ import annotations

import json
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
        self.initialized: bool = False

    def register_tool(self, tool: ToolDefinition) -> None:
        """Register or replace a named tool definition."""
        if not tool.name.strip():
            raise ValueError("tool.name must not be empty")
        self._tools[tool.name] = tool

    @staticmethod
    def _error(req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    def _call_tool(self, req_id: Any, params: Any) -> dict[str, Any]:
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            return self._error(req_id, -32602, "Invalid params: expected tool name")

        name = params["name"]
        arguments = params.get("arguments", {})
        if not isinstance(arguments, dict):
            return self._error(req_id, -32602, "Invalid params: arguments must be an object")

        tool = self._tools.get(name)
        if tool is None:
            return self._error(req_id, -32601, f"Unknown tool: {name}")

        required = tool.input_schema.get("required", [])
        if isinstance(required, list):
            missing = [k for k in required if k not in arguments]
            if missing:
                return self._error(req_id, -32602, f"Missing required argument(s): {', '.join(missing)}")

        try:
            raw_out = tool.handler(arguments)
            text_out = raw_out if isinstance(raw_out, str) else json.dumps(raw_out)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": text_out}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                    "isError": True,
                },
            }

    def handle_message(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        """Dispatch one decoded JSON-RPC message and return response dict or None."""
        has_id = "id" in payload
        req_id = payload.get("id")
        if payload.get("jsonrpc") != "2.0" or not isinstance(payload.get("method"), str):
            return self._error(req_id if has_id else None, -32600, "Invalid JSON-RPC 2.0 request")

        method = payload["method"]
        if not has_id:
            if method == "notifications/initialized":
                self.initialized = True
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": self.server_name, "version": self.version},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            tools_meta = [
                {
                    "name": t.name,
                    "description": t.description,
                    "inputSchema": t.input_schema,
                }
                for _, t in sorted(self._tools.items())
            ]
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools_meta}}

        if method == "tools/call":
            return self._call_tool(req_id, payload.get("params"))

        return self._error(req_id, -32601, f"Method not found: {method}")

    def serve_stdio(self, stdin: TextIO, stdout: TextIO) -> int:
        """Read JSON-RPC lines from stdin and write non-null responses to stdout."""
        responses_written = 0
        for line in stdin:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                decoded = json.loads(stripped)
            except json.JSONDecodeError:
                resp: dict[str, Any] | None = self._error(None, -32700, "Parse error")
            else:
                if not isinstance(decoded, dict):
                    resp = self._error(None, -32600, "Invalid Request: expected JSON object")
                else:
                    resp = self.handle_message(decoded)
            if resp is not None:
                stdout.write(json.dumps(resp) + "\n")
                stdout.flush()
                responses_written += 1
        return responses_written
