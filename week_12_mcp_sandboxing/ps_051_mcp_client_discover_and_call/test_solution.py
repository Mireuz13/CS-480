from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps051_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
MCPRemoteError = mod.MCPRemoteError
MCPClient = mod.MCPClient


class InMemoryMockTransport:
    def __init__(self) -> None:
        self.inbox: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.sent: list[dict[str, Any]] = []
        self.initialized_notified = False

    async def send(self, payload: dict[str, Any]) -> None:
        self.sent.append(payload)
        if "id" not in payload:
            if payload.get("method") == "notifications/initialized":
                self.initialized_notified = True
            return

        req_id = payload["id"]
        method = payload["method"]
        if method == "initialize":
            await self.inbox.put(
                {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2025-03-26", "serverInfo": {"name": "mock"}}}
            )
        elif method == "tools/list":
            cursor = (payload.get("params") or {}).get("cursor")
            if cursor is None:
                await self.inbox.put(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "tools": [{"name": "zeta", "description": "Z", "inputSchema": {"type": "object", "required": ["q"]}}],
                            "nextCursor": "p2",
                        },
                    }
                )
            else:
                await self.inbox.put(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "tools": [{"name": "alpha", "description": "A", "inputSchema": {"type": "object", "required": ["x"]}}],
                            "nextCursor": None,
                        },
                    }
                )
        elif method == "tools/call":
            # Emit interleaved server notification BEFORE matching response
            await self.inbox.put({"jsonrpc": "2.0", "method": "notifications/progress", "params": {"pct": 50}})
            args = payload["params"]["arguments"]
            if args.get("x") == "bad_rpc":
                await self.inbox.put({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32001, "message": "denied"}})
            else:
                await self.inbox.put(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": f"alpha:{args['x']}"}], "isError": False},
                    }
                )

    async def receive(self) -> dict[str, Any]:
        return await self.inbox.get()


async def test_client_handshake_paginated_discovery_and_call() -> None:
    transport = InMemoryMockTransport()
    client = MCPClient(transport)
    info = await client.connect()
    assert info["protocolVersion"] == "2025-03-26"
    assert transport.initialized_notified is True

    tools = await client.discover_tools()
    assert [t.name for t in tools] == ["alpha", "zeta"]

    res = await client.call_tool("alpha", {"x": "42"})
    assert res.text == "alpha:42"
    assert res.is_error is False
    assert len(client.server_notifications) == 1


async def test_client_validates_schema_before_rpc_and_surfaces_remote_error() -> None:
    transport = InMemoryMockTransport()
    client = MCPClient(transport)
    await client.connect()
    await client.discover_tools()

    sent_before = len(transport.sent)
    with pytest.raises(ValueError):
        await client.call_tool("alpha", {})
    assert len(transport.sent) == sent_before

    with pytest.raises(MCPRemoteError):
        await client.call_tool("alpha", {"x": "bad_rpc"})


@pytest.mark.live
async def test_live_mcp_stdio_client_requires_opt_in() -> None:
    if not os.getenv("CS480_LIVE_MCP_CMD"):
        pytest.skip("CS480_LIVE_MCP_CMD not configured for live MCP test")
