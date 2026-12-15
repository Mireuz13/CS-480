from __future__ import annotations

import math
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
    """Scale on queue_depth + in_flight concurrency without letting low I/O CPU shrink active pools."""
    if policy.min_replicas < 1 or policy.max_replicas < policy.min_replicas:
        raise ValueError("Invalid replica bounds in ScalingPolicy")
    if policy.target_concurrency_per_replica < 1:
        raise ValueError("target_concurrency_per_replica must be positive")

    total_work = max(0, metrics.queue_depth + metrics.in_flight)
    work_needed = math.ceil(total_work / policy.target_concurrency_per_replica)
    cpu_needed = math.ceil(metrics.current_replicas * (metrics.cpu_percent / policy.target_cpu_percent))

    # Never shrink below active work demand just because I/O-bound CPU utilization is low!
    raw_desired = max(work_needed, cpu_needed if metrics.cpu_percent > policy.target_cpu_percent else 0)
    bounded = max(policy.min_replicas, min(policy.max_replicas, raw_desired))

    # Immediate scale-up allowed; scale-down respects stabilization cooldown
    if bounded < metrics.current_replicas:
        since_scale_up = metrics.now - metrics.last_scale_up_at
        if since_scale_up < policy.scale_down_cooldown_seconds:
            return min(policy.max_replicas, metrics.current_replicas)

    return bounded
