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
    module_name = f"cs480_ps085_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
CustomerProfile = mod.CustomerProfile
SupportTicket = mod.SupportTicket
TicketAssignment = mod.TicketAssignment
AgentProfile = mod.AgentProfile
MockSupportBackend = mod.MockSupportBackend
collect_customer_ticket_owners = mod.collect_customer_ticket_owners


def test_joins_paginated_tickets_and_resolves_latest_reassigned_owner() -> None:
    customers = [CustomerProfile("c1", "ops@northstar.io", "Northstar")]
    tickets = [
        SupportTicket("tk_3", "c1", "SSO timeout", "2026-02-03T10:00:00Z", "open"),
        SupportTicket("tk_1", "c1", "Invoice CSV", "2026-02-01T09:00:00Z", "resolved"),
        SupportTicket("tk_2", "c1", "Webhook 502", "2026-02-02T14:00:00Z", "open"),
        SupportTicket("tk_other", "c2", "Other customer", "2026-02-02T15:00:00Z", "open"),
    ]
    assignments = [
        # Out-of-order assignment log for tk_1: reassigned ag_1 -> ag_2
        TicketAssignment("tk_1", "ag_2", "2026-02-01T12:00:00Z"),
        TicketAssignment("tk_1", "ag_1", "2026-02-01T09:05:00Z"),
        # tk_2 assigned then cleared to unassigned
        TicketAssignment("tk_2", "ag_1", "2026-02-02T14:10:00Z"),
        TicketAssignment("tk_2", None, "2026-02-02T16:00:00Z"),
        # tk_3 has no assignment history -> unassigned
    ]
    agents = [
        AgentProfile("ag_1", "Elena", "elena@vendor.io"),
        AgentProfile("ag_2", "Marco", "marco@vendor.io"),
    ]
    backend = MockSupportBackend(customers, tickets, assignments, agents, page_size=2)
    res = collect_customer_ticket_owners(backend, "OPS@northstar.io")

    assert [r.ticket_id for r in res] == ["tk_1", "tk_2", "tk_3"]
    assert res[0].owner_id == "ag_2"
    assert res[0].owner_name == "Marco"
    assert res[1].owner_id is None
    assert res[1].owner_name == "unassigned"
    assert res[2].owner_name == "unassigned"


def test_missing_customer_raises() -> None:
    backend = MockSupportBackend([], [], [], [])
    with pytest.raises(LookupError):
        collect_customer_ticket_owners(backend, "nobody@nowhere.io")
