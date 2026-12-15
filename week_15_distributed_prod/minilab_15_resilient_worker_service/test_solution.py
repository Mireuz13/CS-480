from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_minilab15_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
RetryableError = mod.RetryableError
FatalClientError = mod.FatalClientError
BreakerOpenError = mod.BreakerOpenError
StaleEpochError = mod.StaleEpochError
DurableQueue = mod.DurableQueue
HealthController = mod.HealthController
scale_replicas = mod.scale_replicas
LeaderFenceCoordinator = mod.LeaderFenceCoordinator
ResilientUpstreamCaller = mod.ResilientUpstreamCaller
serve_until_shutdown = mod.serve_until_shutdown


def test_queue_enqueue_dedup_lease_ack_and_counts() -> None:
    q = DurableQueue(max_attempts=2)
    q.enqueue("j1", "payload-1")
    q.enqueue("j1", "duplicate")
    assert q.counts() == (1, 0, 0, 0)
    t = q.lease(now=0.0)
    assert t is not None and t.task_id == "j1"
    assert q.counts() == (0, 1, 0, 0)
    q.ack("j1")
    assert q.counts() == (0, 0, 1, 0)


def test_queue_lease_reclaim_and_dlq_routing() -> None:
    q = DurableQueue(max_attempts=2)
    q.enqueue("bad", "x")
    q.lease(now=10.0, visibility_timeout=5.0)
    assert q.reclaim_expired(now=15.0) == ["bad"]
    q.lease(now=20.0, visibility_timeout=5.0)
    assert q.nack("bad", "permanent failure") == "dlq"
    assert q.counts() == (0, 0, 0, 1)


def test_health_controller_protects_warmup_and_handles_draining() -> None:
    hc = HealthController(startup_grace_seconds=30.0, failure_threshold=3)
    w = hc.evaluate(started_at=0.0, now=15.0, ready_flag=False, draining=False, consecutive_failures=5)
    assert w.alive is True and w.ready is False and w.phase == "starting"

    hung = hc.evaluate(started_at=0.0, now=35.0, ready_flag=False, draining=False, consecutive_failures=0)
    assert hung.alive is False

    drain = hc.evaluate(started_at=0.0, now=40.0, ready_flag=True, draining=True, consecutive_failures=0)
    assert drain.alive is True and drain.ready is False and drain.phase == "draining"


def test_health_controller_restarts_post_startup_deadlock() -> None:
    hc = HealthController(startup_grace_seconds=30.0, failure_threshold=2)
    ok = hc.evaluate(started_at=0.0, now=50.0, ready_flag=True, draining=False, consecutive_failures=0)
    assert ok.alive is True and ok.ready is True

    dead = hc.evaluate(started_at=0.0, now=60.0, ready_flag=True, draining=False, consecutive_failures=2)
    assert dead.alive is False and dead.ready is False


def test_autoscaler_scales_up_on_queue_despite_low_cpu_and_honors_cooldown() -> None:
    up = scale_replicas(
        current_replicas=2,
        queue_depth=45,
        in_flight=5,
        cpu_percent=4.0,
        target_concurrency=10,
        min_replicas=1,
        max_replicas=10,
        since_last_scale_up=10.0,
    )
    assert up == 5

    hold = scale_replicas(
        current_replicas=5,
        queue_depth=0,
        in_flight=0,
        cpu_percent=1.0,
        target_concurrency=10,
        min_replicas=1,
        max_replicas=10,
        since_last_scale_up=20.0,
        cooldown_seconds=60.0,
    )
    assert hold == 5


def test_leader_lease_fencing_blocks_stale_zombie_writes() -> None:
    coord = LeaderFenceCoordinator()
    la = coord.acquire("leader-a", now=0.0, ttl=10.0)
    assert la is not None and la.fencing_token == 1
    coord.fenced_commit(1, "offset", "100")

    lb = coord.acquire("leader-b", now=12.0, ttl=10.0)
    assert lb is not None and lb.fencing_token == 2
    coord.fenced_commit(2, "offset", "200")

    with pytest.raises(StaleEpochError):
        coord.fenced_commit(1, "offset", "999")
    assert coord.read_committed("offset") == "200"


async def test_circuit_breaker_retries_then_opens_and_recovers() -> None:
    caller = ResilientUpstreamCaller(failure_threshold=2, recovery_timeout=5.0)
    now = 0.0
    sleep_calls = 0

    async def fake_sleep(_s: float) -> None:
        nonlocal sleep_calls
        sleep_calls += 1

    async def fail_op() -> str:
        raise RetryableError("503")

    with pytest.raises(RetryableError):
        await caller.call(fail_op, max_retries=3, now_fn=lambda: now, sleep_fn=fake_sleep)
    assert caller.state == "open"
    assert sleep_calls == 1

    with pytest.raises(BreakerOpenError):
        await caller.call(fail_op, now_fn=lambda: now + 1.0, sleep_fn=fake_sleep)

    now = 6.0
    out = await caller.call(lambda: _async_val("recovered"), now_fn=lambda: now, sleep_fn=fake_sleep)
    assert out == "recovered"
    assert caller.state == "closed"


async def _async_val(val: str) -> str:
    return val


async def test_fatal_client_error_skips_retries_without_opening_breaker() -> None:
    caller = ResilientUpstreamCaller(failure_threshold=2, recovery_timeout=5.0)
    calls = 0

    async def bad_req() -> str:
        nonlocal calls
        calls += 1
        raise FatalClientError("401 unauthorized")

    with pytest.raises(FatalClientError):
        await caller.call(bad_req, max_retries=4, now_fn=lambda: 0.0)
    assert calls == 1
    assert caller.state == "closed"


async def test_graceful_shutdown_drains_completing_task_cleanly() -> None:
    q = DurableQueue()
    q.enqueue("fast", "1")
    q.enqueue("pending_next", "2")
    ev = asyncio.Event()
    done_list: list[str] = []

    async def worker(t) -> None:
        await asyncio.sleep(0.02)
        done_list.append(t.task_id)

    async def trig() -> None:
        await asyncio.sleep(0.005)
        ev.set()

    t_trig = asyncio.create_task(trig())
    acked, requeued = await serve_until_shutdown(q, worker, ev, drain_timeout=0.1, now_fn=lambda: 0.0)
    await t_trig
    assert acked == ["fast"]
    assert requeued == []
    assert q.counts() == (1, 0, 1, 0)


async def test_graceful_shutdown_requeues_slow_task_when_timeout_expires() -> None:
    q = DurableQueue()
    q.enqueue("slow", "1")
    ev = asyncio.Event()

    async def slow_worker(_t) -> None:
        await asyncio.sleep(0.4)

    async def trig() -> None:
        await asyncio.sleep(0.005)
        ev.set()

    t_trig = asyncio.create_task(trig())
    acked, requeued = await serve_until_shutdown(q, slow_worker, ev, drain_timeout=0.02, now_fn=lambda: 0.0)
    await t_trig
    assert acked == []
    assert requeued == ["slow"]
    assert q.counts() == (1, 0, 0, 0)


def test_validation_guards() -> None:
    with pytest.raises(ValueError):
        DurableQueue(max_attempts=0)
    with pytest.raises(ValueError):
        ResilientUpstreamCaller(failure_threshold=0)
    with pytest.raises(ValueError):
        scale_replicas(
            current_replicas=1,
            queue_depth=0,
            in_flight=0,
            cpu_percent=0.0,
            target_concurrency=0,
            min_replicas=1,
            max_replicas=2,
            since_last_scale_up=0.0,
        )


def test_cooldown_expired_allows_scale_down() -> None:
    shrunk = scale_replicas(
        current_replicas=6,
        queue_depth=10,
        in_flight=0,
        cpu_percent=5.0,
        target_concurrency=10,
        min_replicas=1,
        max_replicas=10,
        since_last_scale_up=120.0,
        cooldown_seconds=60.0,
    )
    assert shrunk == 1
