from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps018_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
handle_handshake_line = mod.handle_handshake_line


def test_initialize_handshake_negotiates_version_and_capabilities() -> None:
    req = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "clientInfo": {"name": "cli"}},
        }
    )
    out = handle_handshake_line(req, "cs480-tools", "1.2.0")
    assert out is not None
    parsed = json.loads(out)
    assert parsed["jsonrpc"] == "2.0"
    assert parsed["id"] == 1
    assert parsed["result"]["protocolVersion"] == "2024-11-05"
    assert "tools" in parsed["result"]["capabilities"]
    assert parsed["result"]["serverInfo"] == {"name": "cs480-tools", "version": "1.2.0"}


def test_unsupported_version_falls_back_to_server_latest() -> None:
    req = json.dumps(
        {"jsonrpc": "2.0", "id": "init-9", "method": "initialize", "params": {"protocolVersion": "1999-01-01"}}
    )
    parsed = json.loads(handle_handshake_line(req, "srv", "0.1"))
    assert parsed["id"] == "init-9"
    assert parsed["result"]["protocolVersion"] == "2025-03-26"


def test_notifications_return_none_and_bad_frames_return_jsonrpc_errors() -> None:
    notif = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert handle_handshake_line(notif, "srv", "1.0") is None

    parse_err = json.loads(handle_handshake_line("{not valid json", "srv", "1.0"))
    assert parse_err["error"]["code"] == -32700

    bad_ver = json.loads(handle_handshake_line('{"jsonrpc": "1.0", "id": 2, "method": "initialize"}', "srv", "1.0"))
    assert bad_ver["error"]["code"] == -32600

    unknown = json.loads(handle_handshake_line('{"jsonrpc": "2.0", "id": 3, "method": "foo/bar"}', "srv", "1.0"))
    assert unknown["error"]["code"] == -32601
