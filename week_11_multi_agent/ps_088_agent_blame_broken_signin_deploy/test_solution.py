from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps088_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
DeployMetadata = mod.DeployMetadata
ErrorLogRecord = mod.ErrorLogRecord
MockIncidentBackend = mod.MockIncidentBackend
diagnose_signin_regression = mod.diagnose_signin_regression


def test_blames_clear_causal_auth_deploy() -> None:
    deploys = [
        DeployMetadata("dep_billing", "billing", "2026-04-01T10:00:00Z", "tax tweak"),
        DeployMetadata("dep_auth_42", "auth", "2026-04-01T12:00:00Z", "jwt key rotation"),
    ]
    errors = [
        ErrorLogRecord("2026-04-01T12:00:30Z", "auth", "/signin", 500, "invalid kid"),
        ErrorLogRecord("2026-04-01T12:01:10Z", "auth", "/signin", 500, "invalid kid"),
        ErrorLogRecord("2026-04-01T12:02:00Z", "auth", "/signin", 500, "invalid kid"),
        ErrorLogRecord("2026-04-01T12:03:00Z", "auth", "/signin", 500, "invalid kid"),
    ]
    res = diagnose_signin_regression(MockIncidentBackend(deploys, errors), window_minutes=20)
    assert res.verdict == "blamed"
    assert res.deploy_id == "dep_auth_42"
    assert res.pre_deploy_errors == 0
    assert res.post_deploy_errors == 4


def test_abstains_when_errors_preexisted_before_deploy() -> None:
    deploys = [DeployMetadata("dep_auth_99", "auth", "2026-04-01T12:00:00Z", "copy tweak")]
    errors = [
        ErrorLogRecord("2026-04-01T11:45:00Z", "auth", "/signin", 500, "upstream down"),
        ErrorLogRecord("2026-04-01T11:50:00Z", "auth", "/signin", 500, "upstream down"),
        ErrorLogRecord("2026-04-01T11:55:00Z", "auth", "/signin", 500, "upstream down"),
        ErrorLogRecord("2026-04-01T12:01:00Z", "auth", "/signin", 500, "upstream down"),
        ErrorLogRecord("2026-04-01T12:05:00Z", "auth", "/signin", 500, "upstream down"),
    ]
    res = diagnose_signin_regression(MockIncidentBackend(deploys, errors), window_minutes=20)
    assert res.verdict == "inconclusive"
    assert res.deploy_id is None


def test_abstains_when_log_coverage_has_blackout_gap() -> None:
    deploys = [DeployMetadata("dep_auth_50", "auth", "2026-04-01T12:00:00Z", "session refactor")]
    errors = [
        ErrorLogRecord("2026-04-01T12:01:00Z", "auth", "/signin", 500, "boom"),
        ErrorLogRecord("2026-04-01T12:02:00Z", "auth", "/signin", 500, "boom"),
        ErrorLogRecord("2026-04-01T12:03:00Z", "auth", "/signin", 500, "boom"),
    ]
    backend = MockIncidentBackend(
        deploys,
        errors,
        missing_windows=[("2026-04-01T11:50:00Z", "2026-04-01T11:59:00Z")],
    )
    res = diagnose_signin_regression(backend, window_minutes=20)
    assert res.verdict == "inconclusive"
    assert res.deploy_id is None


def test_abstains_when_multiple_simultaneous_deploys_compete() -> None:
    deploys = [
        DeployMetadata("dep_a", "edge", "2026-04-01T12:00:00Z", "nginx rules"),
        DeployMetadata("dep_b", "auth", "2026-04-01T12:00:10Z", "token ttl"),
    ]
    errors = [
        ErrorLogRecord("2026-04-01T12:01:00Z", "auth", "/signin", 500, "err"),
        ErrorLogRecord("2026-04-01T12:02:00Z", "auth", "/signin", 500, "err"),
        ErrorLogRecord("2026-04-01T12:03:00Z", "auth", "/signin", 500, "err"),
    ]
    res = diagnose_signin_regression(MockIncidentBackend(deploys, errors), window_minutes=20)
    assert res.verdict == "inconclusive"
    assert res.deploy_id is None


def test_invalid_window_raises() -> None:
    with pytest.raises(ValueError):
        diagnose_signin_regression(MockIncidentBackend([], []), window_minutes=0)
