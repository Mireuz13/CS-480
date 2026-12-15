"""Tests for Exam 05 Station 3 — Agentic RAG & Tool Calling Surgery."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"exam_05_s3_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolItem = mod.ToolItem
validate_search_filter = mod.validate_search_filter
select_crag_context = mod.select_crag_context
select_authorized_tools = mod.select_authorized_tools
dispatch_tool_call = mod.dispatch_tool_call


def test_filter_validator_blocks_tenant_spoof_and_unknown_fields() -> None:
    clean = validate_search_filter(
        {"year": 2025, "domain": "billing"},
        session_tenant="acme",
        allowed_fields=frozenset({"year", "domain"}),
    )
    assert clean == {"tenant": "acme", "year": 2025, "domain": "billing"}

    with pytest.raises(ValueError):
        validate_search_filter(
            {"tenant": "competitor", "year": 2025},
            session_tenant="acme",
            allowed_fields=frozenset({"year"}),
        )
    with pytest.raises(ValueError):
        validate_search_filter(
            {"secret_tier": "vip"},
            session_tenant="acme",
            allowed_fields=frozenset({"year"}),
        )


def test_crag_incorrect_verdict_purges_all_local_docs() -> None:
    verdict, docs = select_crag_context(
        [("Stale 2021 bad guess", 0.22), ("Unrelated doc", 0.10)],
        ["Verified web passage 2026"],
        lower_threshold=0.30,
    )
    assert verdict == "incorrect"
    assert docs == ["Verified web passage 2026"]


def test_rbac_tool_selection_precedes_ranking_and_slicing() -> None:
    tools = [
        ToolItem("delete_ticket", "delete ticket logs", 100, frozenset({"admin"}), (), (), frozenset(), lambda: None),
        ToolItem("purge_audit", "delete audit logs", 100, frozenset({"admin"}), (), (), frozenset(), lambda: None),
        ToolItem("lookup_ticket", "view status logs", 100, frozenset({"readonly", "admin"}), (), (), frozenset(), lambda: None),
    ]
    selected = select_authorized_tools("delete logs", tools, user_role="readonly", max_tools=2, token_budget=300)
    assert [t.name for t in selected] == ["lookup_ticket"]


def test_dispatch_rejects_bool_as_int_unknown_args_rbac_and_redacts_secrets() -> None:
    def refund_fn(charge_id: str, amount_cents: int, reason: str = "duplicate") -> dict[str, object]:
        if charge_id == "BAD":
            raise LookupError("Missing in /srv/db/pool.py postgres://admin:pw@db/prod")
        return {"charge_id": charge_id, "amount_cents": amount_cents, "reason": reason}

    tool = ToolItem(
        "refund_charge",
        "Refund settled charge",
        150,
        frozenset({"admin"}),
        required_args=("charge_id", "amount_cents"),
        int_args=("amount_cents",),
        allowed_args=frozenset({"charge_id", "amount_cents", "reason"}),
        handler=refund_fn,
    )

    # bool impersonating int must be refused
    r_bool = dispatch_tool_call(tool, '{"charge_id": "C1", "amount_cents": true}', user_role="admin")
    assert not r_bool["ok"] and r_bool["retryable"] is True

    # unknown typo key must be refused instead of silently dropped
    r_typo = dispatch_tool_call(
        tool, '{"charge_id": "C1", "amount_cents": 500, "reazon": "outage"}', user_role="admin"
    )
    assert not r_typo["ok"] and r_typo.get("field") == "reazon"

    # permission denied must set retryable=False
    r_perm = dispatch_tool_call(tool, '{"charge_id": "C1", "amount_cents": 500}', user_role="readonly")
    assert not r_perm["ok"] and r_perm["retryable"] is False

    # runtime LookupError must redact server paths & postgres DSN
    r_err = dispatch_tool_call(tool, '{"charge_id": "BAD", "amount_cents": 500}', user_role="admin")
    assert not r_err["ok"]
    assert "postgres://" not in r_err["error"]
    assert "/srv/db/pool.py" not in r_err["error"]
