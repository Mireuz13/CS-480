from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps096_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ProbePolicy = mod.ProbePolicy
WorkerRuntimeState = mod.WorkerRuntimeState
evaluate_health_probes = mod.evaluate_health_probes


def test_ready_healthy_worker_smoke() -> None:
    pol = ProbePolicy(startup_grace_seconds=45.0, heartbeat_timeout_seconds=10.0, failure_threshold=3)
    state = WorkerRuntimeState(phase="ready", started_at=0.0, last_heartbeat_at=98.0, model_loaded=True)
    res = evaluate_health_probes(state, pol, now=100.0)
    assert res.alive is True and res.ready is True and res.action == "serve"


def test_warmup_worker_stays_alive_not_ready_without_crashloop() -> None:
    pol = ProbePolicy(startup_grace_seconds=45.0, heartbeat_timeout_seconds=10.0, failure_threshold=3)
    loading = WorkerRuntimeState(
        phase="starting",
        started_at=10.0,
        last_heartbeat_at=10.0,
        model_loaded=False,
        consecutive_failures=5,
    )
    # At t=30s (elapsed 20s <= 45s): MUST stay alive, yet refuse traffic (ready=False)!
    res = evaluate_health_probes(loading, pol, now=30.0)
    assert res.alive is True
    assert res.ready is False
    assert res.action == "wait_warmup"

    # Past 45s grace -> hung startup -> restart cleanly!
    hung = evaluate_health_probes(loading, pol, now=70.0)
    assert hung.alive is False and hung.action == "restart"


def test_post_warmup_transient_and_deadlock_thresholds() -> None:
    pol = ProbePolicy(startup_grace_seconds=30.0, heartbeat_timeout_seconds=10.0, failure_threshold=3)
    glitched = WorkerRuntimeState(
        phase="ready",
        started_at=0.0,
        last_heartbeat_at=99.0,
        model_loaded=True,
        consecutive_failures=1,
    )
    # 1 transient fail pulls readiness without restarting pod yet
    v1 = evaluate_health_probes(glitched, pol, now=100.0)
    assert v1.alive is True and v1.ready is False

    # Stale heartbeat kills deadlocked worker
    stale = WorkerRuntimeState(phase="ready", started_at=0.0, last_heartbeat_at=50.0, model_loaded=True)
    v2 = evaluate_health_probes(stale, pol, now=100.0)
    assert v2.alive is False and v2.action == "restart"
