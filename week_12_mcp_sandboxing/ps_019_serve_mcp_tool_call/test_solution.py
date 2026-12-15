from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps019_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolDefinition = mod.ToolDefinition
MCPToolServer = mod.MCPToolServer


def _make_server():
    srv = MCPToolServer("demo", "1.0")
    srv.register_tool(
        ToolDefinition(
            name="add",
            description="Add two numbers",
            input_schema={
                "type": "object",
                "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
                "required": ["a", "b"],
            },
            handler=lambda args: str(args["a"] + args["b"]),
        )
    )
    srv.register_tool(
        ToolDefinition(
            name="divide",
            description="Divide numerator by denominator",
            input_schema={
                "type": "object",
                "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
                "required": ["a", "b"],
            },
            handler=lambda args: str(args["a"] / args["b"]),
        )
    )
    return srv


def test_stdio_lifecycle_lists_and_calls_tools_cleanly() -> None:
    srv = _make_server()
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "add", "arguments": {"a": 4, "b": 9}}},
    ]
    stdin = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    stdout = io.StringIO()
    count = srv.serve_stdio(stdin, stdout)
    assert count == 3
    frames = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert [f["id"] for f in frames] == [1, 2, 3]
    assert [t["name"] for t in frames[1]["result"]["tools"]] == ["add", "divide"]
    assert frames[2]["result"] == {"content": [{"type": "text", "text": "13"}], "isError": False}


def test_runtime_tool_error_sets_is_error_true_while_schema_and_unknown_return_rpc_error() -> None:
    srv = _make_server()
    div_zero = srv.handle_message(
        {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "divide", "arguments": {"a": 1, "b": 0}}}
    )
    assert div_zero is not None
    assert div_zero["result"]["isError"] is True
    assert "ZeroDivisionError" in div_zero["result"]["content"][0]["text"]

    missing_arg = srv.handle_message(
        {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "add", "arguments": {"a": 1}}}
    )
    assert missing_arg is not None and missing_arg["error"]["code"] == -32602

    unknown_tool = srv.handle_message(
        {"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "nope", "arguments": {}}}
    )
    assert unknown_tool is not None and unknown_tool["error"]["code"] == -32601
