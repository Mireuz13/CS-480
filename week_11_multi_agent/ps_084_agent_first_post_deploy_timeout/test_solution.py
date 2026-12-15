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
    module_name = f"cs480_ps084_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
DeployEvent = mod.DeployEvent
ServiceLogEntry = mod.ServiceLogEntry
MockLogBackend = mod.MockLogBackend
find_first_post_deploy_timeout = mod.find_first_post_deploy_timeout


def test_correlates_latest_deploy_and_earliest_post_deploy_timeout() -> None:
    deploys = [
        # Notice unsorted deploys + timezone offset on latest deploy (11:00 -03:00 == 14:00Z)
        DeployEvent("dep_old", "checkout", "2026-03-01T10:00:00Z", "sha1"),
        DeployEvent("dep_latest", "checkout", "2026-03-01T11:00:00-03:00", "sha2"),
    ]
    logs = [
        # Timeout strictly before dep_latest (13:55Z) -> must ignore!
        ServiceLogEntry("log_pre", "checkout", "2026-03-01T13:55:00Z", "timeout", 504, "db slow"),
        # Unrelated healthy 200 after deploy
        ServiceLogEntry("log_ok", "checkout", "2026-03-01T14:01:00Z", "request", 200, "ok"),
        # Later post-deploy timeout appearing earlier in page 1 than earliest timeout!
        ServiceLogEntry("log_late", "checkout", "2026-03-01T14:12:00Z", "timeout", 504, "gateway"),
        # Earliest post-deploy timeout on page 2 with timezone offset (14:03Z)
        ServiceLogEntry("log_first", "checkout", "2026-03-01T16:03:00+02:00", "upstream_err", 504, "redis 504"),
        # Different service
        ServiceLogEntry("log_other", "auth", "2026-03-01T14:00:01Z", "timeout", 504, "auth"),
    ]
    backend = MockLogBackend(deploys, logs, page_size=2)
    finding = find_first_post_deploy_timeout(backend, "checkout")
    assert finding is not None
    assert finding.deploy_id == "dep_latest"
    assert finding.log_id == "log_first"
    assert finding.timeout_timestamp_utc == "2026-03-01T14:03:00Z"


def test_returns_none_when_no_post_deploy_timeout_and_raises_without_deploys() -> None:
    deploys = [DeployEvent("dep_1", "payments", "2026-03-01T15:00:00Z", "sha")]
    logs = [ServiceLogEntry("l1", "payments", "2026-03-01T14:59:59Z", "timeout", 504, "old")]
    backend = MockLogBackend(deploys, logs)
    assert find_first_post_deploy_timeout(backend, "payments") is None

    with pytest.raises(LookupError):
        find_first_post_deploy_timeout(backend, "unknown_service")
