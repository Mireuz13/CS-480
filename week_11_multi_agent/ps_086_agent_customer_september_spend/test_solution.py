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
    module_name = f"cs480_ps086_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
CustomerRecord = mod.CustomerRecord
LedgerTransaction = mod.LedgerTransaction
MockLedgerBackend = mod.MockLedgerBackend
calculate_september_spend = mod.calculate_september_spend


def test_paginated_net_spend_handles_refunds_statuses_and_utc_boundaries() -> None:
    customers = [CustomerRecord("cust_1", "ana@acme.dev", "Ana"), CustomerRecord("cust_2", "bob@acme.dev", "Bob")]
    txs = [
        # Aug 31 23:30 UTC -> 2025-09-01T01:30+02:00 is actually August 31 UTC! Must exclude!
        LedgerTransaction("tx_aug", "cust_1", "2025-09-01T01:30:00+02:00", "charge", "settled", 9900),
        # Inside September (page 1 & 2 & 3)
        LedgerTransaction("tx_1", "cust_1", "2025-09-01T00:00:00Z", "charge", "settled", 5000),
        LedgerTransaction("tx_2", "cust_1", "2025-09-12T10:00:00Z", "charge", "pending", 4000),
        LedgerTransaction("tx_3", "cust_1", "2025-09-15T12:00:00Z", "refund", "settled", 1200),
        LedgerTransaction("tx_4", "cust_1", "2025-09-30T22:00:00-01:00", "charge", "settled", 2500),  # 23:00Z -> IN
        # Oct 1 00:00:00Z exact half-open boundary -> exclude!
        LedgerTransaction("tx_oct", "cust_1", "2025-10-01T00:00:00Z", "charge", "settled", 7700),
        LedgerTransaction("tx_other", "cust_2", "2025-09-05T00:00:00Z", "charge", "settled", 10000),
    ]
    backend = MockLedgerBackend(customers, txs, page_size=2)
    summary = calculate_september_spend(backend, "ANA@acme.dev", year=2025)
    assert summary.customer_id == "cust_1"
    assert summary.gross_charges_cents == 7500
    assert summary.refunds_cents == 1200
    assert summary.net_spend_cents == 6300
    assert summary.transaction_count == 3
    assert summary.included_tx_ids == ["tx_1", "tx_3", "tx_4"]


def test_unknown_customer_raises_lookup_error() -> None:
    backend = MockLedgerBackend([], [])
    with pytest.raises(LookupError):
        calculate_september_spend(backend, "missing@acme.dev")
