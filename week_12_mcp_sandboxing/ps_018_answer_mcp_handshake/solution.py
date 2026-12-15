from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

DEFAULT_SUPPORTED_VERSIONS: tuple[str, ...] = ("2025-03-26", "2024-11-05")


def _err_response(req_id: Any, code: int, message: str) -> str:
    return json.dumps(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": message},
        }
    )


def handle_handshake_line(
    raw_line: str,
    server_name: str,
    server_version: str,
    *,
    supported_versions: Sequence[str] = DEFAULT_SUPPORTED_VERSIONS,
) -> str | None:
    """Process one JSON-RPC MCP initialize/notification line and return JSON line or None."""
    if not supported_versions:
        raise ValueError("supported_versions must not be empty")

    try:
        msg = json.loads(raw_line)
    except json.JSONDecodeError:
        return _err_response(None, -32700, "Parse error: invalid JSON")

    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        req_id = msg.get("id") if isinstance(msg, dict) and "id" in msg else None
        return _err_response(req_id, -32600, "Invalid Request: expected jsonrpc '2.0'")

    method = msg.get("method")
    has_id = "id" in msg
    req_id = msg.get("id")
    if not isinstance(method, str) or not method:
        return _err_response(req_id if has_id else None, -32600, "Invalid Request: missing method")

    if not has_id:
        # JSON-RPC 2.0 notifications never receive a response frame
        return None

    if method == "initialize":
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
        requested_ver = params.get("protocolVersion") if isinstance(params, dict) else None
        negotiated = (
            requested_ver
            if isinstance(requested_ver, str) and requested_ver in supported_versions
            else supported_versions[0]
        )
        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": negotiated,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": server_name, "version": server_version},
                },
            }
        )

    return _err_response(req_id, -32601, f"Method not found: {method}")
