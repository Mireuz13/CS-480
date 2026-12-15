from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps045_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TraceTurn = mod.TraceTurn
find_first_divergent_turn = mod.find_first_divergent_turn


def test_identical_traces_ignoring_telemetry_return_none() -> None:
    exp = [
        TraceTurn(0, "read", {"path": "a.py", "limit": 50}, "ok", latency_ms=10, timestamp="10:00"),
        TraceTurn(1, "edit", {"path": "a.py"}, "ok", latency_ms=25, timestamp="10:01"),
    ]
    obs = [
        TraceTurn(0, "read", {"limit": 50, "path": "a.py"}, "ok", latency_ms=999, timestamp="12:30"),
        TraceTurn(1, "edit", {"path": "a.py"}, "ok", latency_ms=12, timestamp="12:31"),
    ]
    assert find_first_divergent_turn(exp, obs) is None


def test_pinpoints_earliest_tool_args_outcome_or_length_divergence() -> None:
    exp = [
        TraceTurn(0, "search", {"q": "jwt"}),
        TraceTurn(1, "read", {"path": "auth.py"}),
        TraceTurn(2, "test", {"suite": "auth"}),
    ]
    obs_args = [
        TraceTurn(0, "search", {"q": "jwt"}),
        TraceTurn(1, "read", {"path": "wrong_file.py"}),
        TraceTurn(2, "finish", {}),
    ]
    div1 = find_first_divergent_turn(exp, obs_args)
    assert div1 is not None and div1.turn_index == 1 and div1.kind == "args_mismatch"

    obs_short = exp[:2]
    div2 = find_first_divergent_turn(exp, obs_short)
    assert div2 is not None and div2.turn_index == 2 and div2.kind == "missing_trailing_turn"

    obs_long = [*exp, TraceTurn(3, "extra_call", {})]
    div3 = find_first_divergent_turn(exp, obs_long)
    assert div3 is not None and div3.turn_index == 3 and div3.kind == "extra_trailing_turn"

    obs_fail = [exp[0], TraceTurn(1, "read", {"path": "auth.py"}, status="error"), exp[2]]
    assert find_first_divergent_turn(exp, obs_fail, compare_outcome=True).kind == "outcome_mismatch"
    assert find_first_divergent_turn(exp, obs_fail, compare_outcome=False) is None
