from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class ProbePolicy:
    """Kubernetes-style startup, readiness, and liveness probe thresholds."""

    startup_grace_seconds: float = 45.0
    heartbeat_timeout_seconds: float = 15.0
    failure_threshold: int = 3


@dataclass(frozen=True, slots=True)
class WorkerRuntimeState:
    """Live worker state inspected by container health checks."""

    phase: Literal["starting", "ready", "draining"]
    started_at: float
    last_heartbeat_at: float
    model_loaded: bool
    consecutive_failures: int = 0
    draining: bool = False


@dataclass(frozen=True, slots=True)
class ProbeVerdict:
    """Probe outputs and orchestrator lifecycle action."""

    alive: bool
    ready: bool
    action: Literal["serve", "wait_warmup", "drain", "restart"]
    reason: str


def evaluate_health_probes(
    state: WorkerRuntimeState,
    policy: ProbePolicy,
    *,
    now: float,
) -> ProbeVerdict:
    """Decouple startup grace / readiness / liveness so loading workers survive warmup."""
    if policy.startup_grace_seconds <= 0 or policy.heartbeat_timeout_seconds <= 0 or policy.failure_threshold < 1:
        raise ValueError("Invalid ProbePolicy thresholds")

    if state.phase == "starting":
        elapsed_startup = now - state.started_at
        if elapsed_startup <= policy.startup_grace_seconds:
            return ProbeVerdict(
                alive=True,
                ready=False,
                action="wait_warmup",
                reason=f"Warming up ({elapsed_startup:.1f}s <= {policy.startup_grace_seconds:.1f}s grace)",
            )
        return ProbeVerdict(
            alive=False,
            ready=False,
            action="restart",
            reason="Startup exceeded startup_grace_seconds without finishing warmup",
        )

    if state.draining or state.phase == "draining":
        return ProbeVerdict(
            alive=True,
            ready=False,
            action="drain",
            reason="Worker draining traffic cleanly",
        )

    stale_heartbeat = (now - state.last_heartbeat_at) > policy.heartbeat_timeout_seconds
    if state.consecutive_failures >= policy.failure_threshold or stale_heartbeat or not state.model_loaded:
        return ProbeVerdict(
            alive=False,
            ready=False,
            action="restart",
            reason="Post-startup deadlock, stale heartbeat, or unloaded model",
        )

    is_ready = state.consecutive_failures == 0
    return ProbeVerdict(
        alive=True,
        ready=is_ready,
        action="serve" if is_ready else "drain",
        reason="Worker healthy and serving" if is_ready else "Transient probe failure below threshold",
    )
