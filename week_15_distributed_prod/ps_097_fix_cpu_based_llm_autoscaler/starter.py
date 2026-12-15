from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ClusterMetrics:
    """Instantaneous telemetry emitted by an LLM agent worker pool."""

    current_replicas: int
    cpu_percent: float
    queue_depth: int
    in_flight: int
    last_scale_up_at: float
    now: float


@dataclass(frozen=True, slots=True)
class ScalingPolicy:
    """Autoscaler thresholds and stabilization limits."""

    min_replicas: int = 2
    max_replicas: int = 16
    target_concurrency_per_replica: int = 10
    target_cpu_percent: float = 70.0
    scale_down_cooldown_seconds: float = 120.0


def recommend_replica_count(metrics: ClusterMetrics, policy: ScalingPolicy) -> int:
    """BUGGY STARTER: scales from CPU ratio alone, shrinking I/O-bound LLM pools under queue load."""
    cpu_ratio = metrics.cpu_percent / policy.target_cpu_percent
    desired = round(metrics.current_replicas * cpu_ratio)
    return max(policy.min_replicas, min(policy.max_replicas, desired))
