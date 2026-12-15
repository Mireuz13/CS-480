from __future__ import annotations

import json
from typing import Any


class MCPMessageRouter:
    """JSON-RPC 2.0 compliant MCP router that handles notifications silently."""

    def __init__(self) -> None:
        self.initialized = False
        self.cancelled_ids: set[Any] = set()
        self.progress_events: list[dict[str, Any]] = []

    def dispatch(self, message: dict[str, Any]) -> dict[str, Any] | None:
        """Process one decoded JSON-RPC message; return None for any notification."""
        has_id = "id" in message
        req_id = message.get("id")
        method = message.get("method")

        if message.get("jsonrpc") != "2.0" or not isinstance(method, str) or not method:
            if not has_id:
                return None
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32600, "message": "Invalid Request"},
            }

        if not has_id:
            raw_params = message.get("params")
            params: dict[str, Any] = raw_params if isinstance(raw_params, dict) else {}
            if method == "notifications/initialized":
                self.initialized = True
            elif method == "notifications/cancelled" and "requestId" in params:
                self.cancelled_ids.add(params["requestId"])
            elif method == "notifications/progress":
                self.progress_events.append(dict(params))
            return None

        if method == "initialize":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"capabilities": {"tools": {}}}}

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def process_ndjson_stream(self, lines: list[str]) -> list[str]:
        """Process incoming NDJSON lines and emit serialized response lines."""
        out: list[str] = []
        for raw in lines:
            if not raw.strip():
                continue
            reply = self.dispatch(json.loads(raw))
            if reply is not None:
                out.append(json.dumps(reply))
        return out
