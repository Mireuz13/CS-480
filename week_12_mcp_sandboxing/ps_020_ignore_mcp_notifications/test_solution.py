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
    module_name = f"cs480_ps020_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
MCPMessageRouter = mod.MCPMessageRouter


def test_requests_smoke_passes() -> None:
    router = MCPMessageRouter()
    resp_init = router.dispatch({"jsonrpc": "2.0", "id": 0, "method": "initialize"})
    resp_ping = router.dispatch({"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert resp_init is not None and resp_init["id"] == 0
    assert resp_ping is not None and resp_ping["id"] == 1


def test_notifications_never_emit_response_yet_update_state() -> None:
    router = MCPMessageRouter()
    lines = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progress": 50}}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 99}}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/custom_unknown"}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
    ]
    responses = router.process_ndjson_stream(lines)
    assert len(responses) == 2
    assert [json.loads(r)["id"] for r in responses] == [1, 2]
    assert router.initialized is True
    assert 99 in router.cancelled_ids
    assert len(router.progress_events) == 1
