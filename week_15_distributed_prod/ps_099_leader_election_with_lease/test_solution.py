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
    module_name = f"cs480_ps099_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
LeaseLostError = mod.LeaseLostError
StaleFencingTokenError = mod.StaleFencingTokenError
LeaderLeaseStore = mod.LeaderLeaseStore
FencedStateStore = mod.FencedStateStore


def test_lease_acquisition_renewal_and_zombie_fencing_blocks_split_brain() -> None:
    leases = LeaderLeaseStore()
    store = FencedStateStore()

    lease_a = leases.try_acquire("node-a", now=0.0, ttl_seconds=10.0)
    assert lease_a is not None and lease_a.fencing_token == 1
    assert leases.try_acquire("node-b", now=5.0, ttl_seconds=10.0) is None

    # node-a renews cleanly at t=6.0 -> expires at 16.0
    renewed = leases.renew("node-a", 1, now=6.0, ttl_seconds=10.0)
    assert renewed.expires_at == 16.0
    store.write(1, "cursor", "offset=10")

    # node-a freezes until t=20.0 -> lease expires, node-b wins epoch 2 and writes!
    lease_b = leases.try_acquire("node-b", now=20.0, ttl_seconds=10.0)
    assert lease_b is not None and lease_b.fencing_token == 2
    store.write(2, "cursor", "offset=20")

    # Zombie node-a wakes up late and tries writing with stale token 1 -> blocked cleanly!
    with pytest.raises(StaleFencingTokenError):
        store.write(1, "cursor", "offset=CORRUPT")
    assert store.read("cursor") == "offset=20"

    # Zombie renewal also fails cleanly
    with pytest.raises(LeaseLostError):
        leases.renew("node-a", 1, now=21.0, ttl_seconds=10.0)


def test_voluntary_release_allows_immediate_failover_with_next_epoch() -> None:
    leases = LeaderLeaseStore()
    l1 = leases.try_acquire("node-a", now=0.0, ttl_seconds=30.0)
    assert l1 is not None
    assert leases.release("node-a", l1.fencing_token) is True
    assert leases.current_leader(now=1.0) is None
    l2 = leases.try_acquire("node-b", now=1.0, ttl_seconds=30.0)
    assert l2 is not None and l2.fencing_token > l1.fencing_token
