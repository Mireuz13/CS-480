from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps097_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ClusterMetrics = mod.ClusterMetrics
ScalingPolicy = mod.ScalingPolicy
recommend_replica_count = mod.recommend_replica_count


def test_high_cpu_scale_smoke() -> None:
    pol = ScalingPolicy(min_replicas=2, max_replicas=12, target_concurrency_per_replica=10)
    m = ClusterMetrics(current_replicas=4, cpu_percent=105.0, queue_depth=35, in_flight=20, last_scale_up_at=0.0, now=500.0)
    assert recommend_replica_count(m, pol) == 6


def test_scales_up_on_queue_backlog_even_when_io_cpu_is_idle() -> None:
    pol = ScalingPolicy(min_replicas=2, max_replicas=16, target_concurrency_per_replica=10)
    # 58 pending/active LLM calls while CPU sits at 6% waiting on API responses -> must scale to 6, NOT down to 2!
    m = ClusterMetrics(current_replicas=4, cpu_percent=6.0, queue_depth=50, in_flight=8, last_scale_up_at=0.0, now=500.0)
    assert recommend_replica_count(m, pol) == 6


def test_respects_scale_down_cooldown_until_expired() -> None:
    pol = ScalingPolicy(min_replicas=2, max_replicas=16, target_concurrency_per_replica=10, scale_down_cooldown_seconds=120.0)
    recent = ClusterMetrics(current_replicas=6, cpu_percent=2.0, queue_depth=0, in_flight=0, last_scale_up_at=100.0, now=150.0)
    assert recommend_replica_count(recent, pol) == 6

    cooled = ClusterMetrics(current_replicas=6, cpu_percent=2.0, queue_depth=0, in_flight=0, last_scale_up_at=100.0, now=230.0)
    assert recommend_replica_count(cooled, pol) == 2
