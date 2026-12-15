from __future__ import annotations

import json
from typing import Any


class MCPMessageRouter:
    """BUGGY STARTER: emits JSON-RPC responses even for notifications missing 'id'."""

    def __init__(self) -> None:
        self.initialized = False
        self.cancelled_ids: set[Any] = set()
        self.progress_events: list[dict[str, Any]] = []

    def dispatch(self, message: dict[str, Any]) -> dict[str, Any] | None:
        """Process one decoded JSON-RPC message (BUG: replies to notifications!)."""
        method = message.get("method")
        req_id = message.get("id")

        if method == "notifications/initialized":
            self.initialized = True
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "notifications/cancelled":
            params = message.get("params") or {}
            if "requestId" in params:
                self.cancelled_ids.add(params["requestId"])
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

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
