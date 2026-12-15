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
    """BUGGY STARTER: conflates readiness with liveness and kills workers during warmup."""
    if not state.model_loaded:
        return ProbeVerdict(
            alive=False,
            ready=False,
            action="restart",
            reason="Model not loaded yet",
        )
    if state.consecutive_failures >= policy.failure_threshold:
        return ProbeVerdict(
            alive=False,
            ready=False,
            action="restart",
            reason="Exceeded failure threshold",
        )
    if state.draining or state.phase == "draining":
        return ProbeVerdict(
            alive=True,
            ready=False,
            action="drain",
            reason="Worker draining before shutdown",
        )
    return ProbeVerdict(
        alive=True,
        ready=True,
        action="serve",
        reason="Healthy and ready",
    )
