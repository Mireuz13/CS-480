"""Tests for MP5 Part 1 — Safe Support Desk Tooling Framework."""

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
    module_name = f"mp05_p1_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
DeskToolCall = mod.DeskToolCall
SupportToolDefinition = mod.SupportToolDefinition
redact_secrets_and_paths = mod.redact_secrets_and_paths
create_default_support_desk_platform = mod.create_default_support_desk_platform


def test_default_platform_builds_strict_json_schemas() -> None:
    platform, _ = create_default_support_desk_platform()
    specs = {s["function"]["name"]: s["function"] for s in platform.list_specs()}
    assert set(specs.keys()) == {
        "escalate_ticket",
        "lookup_ticket",
        "refund_charge",
        "update_ticket_priority",
    }
    refund_params = specs["refund_charge"]["parameters"]
    assert refund_params["additionalProperties"] is False
    assert refund_params["required"] == ["charge_id", "amount_cents", "reason"]
    assert refund_params["properties"]["amount_cents"]["type"] == "integer"
    assert refund_params["properties"]["reason"]["enum"] == ["duplicate", "outage", "billing_error"]


def test_rbac_first_dynamic_toolset_selection_excludes_privileged_tools() -> None:
    platform, _ = create_default_support_desk_platform()
    selected = platform.select_tools(
        "refund duplicate charge immediately",
        user_role="readonly",
        token_budget=400,
    )
    assert [t.name for t in selected] == ["lookup_ticket"]

    selected_l1 = platform.select_tools(
        "escalate security ticket",
        user_role="agent_l1",
        token_budget=260,
    )
    names_l1 = [t.name for t in selected_l1]
    assert "lookup_ticket" in names_l1
    assert "escalate_ticket" in names_l1
    assert "refund_charge" not in names_l1


def test_exclusion_aware_router_routes_correctly_and_handles_no_tool() -> None:
    platform, _ = create_default_support_desk_platform()
    assert (
        platform.route_query("Issue money refund for duplicate charge", user_role="admin")
        == "refund_charge"
    )
    assert (
        platform.route_query("Check status of ticket", user_role="readonly")
        == "lookup_ticket"
    )
    assert (
        platform.route_query("Escalate blocking incident to security", user_role="agent_l1")
        == "escalate_ticket"
    )
    assert platform.route_query("What is the weather in Tokyo?", user_role="admin") is None
    # Privileged query for readonly role must NOT route to admin-only tool
    assert platform.route_query("Refund duplicate charge", user_role="readonly") is None


def test_happy_path_dispatches_update_and_refund_preserving_call_id() -> None:
    platform, store = create_default_support_desk_platform()

    r_prio = platform.execute_call(
        DeskToolCall("c1", "update_ticket_priority", '{"ticket_id": "TKT-1001", "priority": "urgent"}', "agent_l1")
    )
    assert r_prio.ok and r_prio.call_id == "c1"
    assert store["tickets"]["TKT-1001"]["priority"] == "urgent"

    r_ref = platform.execute_call(
        DeskToolCall(
            "c2",
            "refund_charge",
            '{"charge_id": "CHG-501", "amount_cents": 2500, "reason": "duplicate"}',
            "admin",
        )
    )
    assert r_ref.ok and store["charges"]["CHG-501"]["refunded"] is True


def test_blocks_rbac_violation_as_non_retryable() -> None:
    platform, store = create_default_support_desk_platform()
    res = platform.execute_call(
        DeskToolCall(
            "c_rbac",
            "refund_charge",
            '{"charge_id": "CHG-501", "amount_cents": 1000, "reason": "duplicate"}',
            "agent_l1",
        )
    )
    assert not res.ok
    assert res.error is not None
    assert res.error.error_code == "permission_denied"
    assert res.error.retryable is False
    assert store["charges"]["CHG-501"]["refunded"] is False


def test_refuses_hallucinated_extra_keys_and_bool_as_int() -> None:
    platform, _ = create_default_support_desk_platform()

    typo_res = platform.execute_call(
        DeskToolCall(
            "c_typo",
            "refund_charge",
            '{"charge_id": "CHG-501", "amount_cents": 500, "reazon": "duplicate", "reason": "duplicate"}',
            "admin",
        )
    )
    assert not typo_res.ok and typo_res.error is not None
    assert typo_res.error.error_code == "unknown_argument"
    assert typo_res.error.field == "reazon"
    assert typo_res.error.retryable is True

    bool_res = platform.execute_call(
        DeskToolCall(
            "c_bool",
            "refund_charge",
            '{"charge_id": "CHG-501", "amount_cents": true, "reason": "duplicate"}',
            "admin",
        )
    )
    assert not bool_res.ok and bool_res.error is not None
    assert bool_res.error.error_code == "type_mismatch"
    assert bool_res.error.field == "amount_cents"
    assert bool_res.error.retryable is True


def test_refuses_out_of_range_invalid_enum_missing_required_and_malformed_json() -> None:
    platform, _ = create_default_support_desk_platform()

    out_range = platform.execute_call(
        DeskToolCall("c_rng", "refund_charge", '{"charge_id": "CHG-501", "amount_cents": 0, "reason": "duplicate"}', "admin")
    )
    assert not out_range.ok and out_range.error is not None and out_range.error.error_code == "out_of_range"

    bad_enum = platform.execute_call(
        DeskToolCall("c_en", "update_ticket_priority", '{"ticket_id": "TKT-1001", "priority": "CRITICAL"}', "admin")
    )
    assert not bad_enum.ok and bad_enum.error is not None
    assert bad_enum.error.error_code == "invalid_enum"
    assert "urgent" in bad_enum.error.allowed_values

    missing = platform.execute_call(
        DeskToolCall("c_mis", "lookup_ticket", "{}", "readonly")
    )
    assert not missing.ok and missing.error is not None and missing.error.error_code == "missing_required"

    bad_json = platform.execute_call(
        DeskToolCall("c_js", "lookup_ticket", "{broken", "readonly")
    )
    assert not bad_json.ok and bad_json.error is not None and bad_json.error.error_code == "invalid_json"

    arr_json = platform.execute_call(
        DeskToolCall("c_arr", "lookup_ticket", "[1, 2]", "readonly")
    )
    assert not arr_json.ok and arr_json.error is not None and arr_json.error.error_code == "invalid_arguments_shape"


def test_unknown_tool_and_secret_path_redaction_in_not_found_error() -> None:
    platform, _ = create_default_support_desk_platform()

    unk = platform.execute_call(DeskToolCall("c_u", "drop_tables", "{}", "admin"))
    assert not unk.ok and unk.error is not None and unk.error.error_code == "unknown_tool"

    missing_tkt = platform.execute_call(
        DeskToolCall("c_nf", "lookup_ticket", '{"ticket_id": "TKT-9999"}', "readonly")
    )
    assert not missing_tkt.ok and missing_tkt.error is not None
    assert missing_tkt.error.error_code == "not_found"
    assert missing_tkt.error.retryable is True
    assert "/srv/db.py" not in missing_tkt.error.message
    assert "postgres://" not in missing_tkt.error.message
    assert "pw@" not in missing_tkt.error.message
    assert "Bearer [REDACTED_TOKEN]" in redact_secrets_and_paths("Bearer tok12345 sk-live-abcdef12")


def test_registration_and_budget_validation_guards() -> None:
    platform, _ = create_default_support_desk_platform()
    with pytest.raises(ValueError):
        platform.select_tools("q", user_role="readonly", token_budget=50)  # pinned lookup is 120t!
    with pytest.raises(ValueError):
        platform.register_tool(
            SupportToolDefinition(
                name="_priv",
                handler=lambda x: x,  # type: ignore[arg-type,return-value]
                description="bad",
                tags=(),
                allowed_roles=frozenset({"admin"}),
                token_cost=10,
            )
        )
    with pytest.raises(ValueError):
        platform.register_tool(
            SupportToolDefinition(
                name="lookup_ticket",
                handler=lambda ticket_id: ticket_id,
                description="dup",
                tags=(),
                allowed_roles=frozenset({"admin"}),
                token_cost=10,
            )
        )


def test_route_query_abstains_on_ambiguous_or_missing_authorization() -> None:
    platform, _ = create_default_support_desk_platform()
    assert platform.route_query("priority", user_role="no_such_role") is None
    with pytest.raises(ValueError):
        platform.route_query("   ", user_role="admin")


def test_min_str_length_and_null_enforcement() -> None:
    platform, _ = create_default_support_desk_platform()
    short_id = platform.execute_call(
        DeskToolCall("c_short", "lookup_ticket", '{"ticket_id": "T1"}', "readonly")
    )
    assert not short_id.ok and short_id.error is not None
    assert short_id.error.error_code == "invalid_length"

    null_arg = platform.execute_call(
        DeskToolCall("c_null", "lookup_ticket", '{"ticket_id": null}', "readonly")
    )
    assert not null_arg.ok and null_arg.error is not None
    assert null_arg.error.error_code == "missing_required"


def test_excessive_refund_triggers_non_retryable_runtime_error() -> None:
    platform, _ = create_default_support_desk_platform()
    over = platform.execute_call(
        DeskToolCall(
            "c_over",
            "refund_charge",
            '{"charge_id": "CHG-501", "amount_cents": 99000, "reason": "duplicate"}',
            "admin",
        )
    )
    assert not over.ok and over.error is not None
    assert over.error.error_code == "tool_runtime_error"
    assert over.error.retryable is False
