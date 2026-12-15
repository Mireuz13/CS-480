"""Tests for MP5 Part 2 — Concurrent, Idempotent & Workspace Support Desk Tools."""

from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
import time
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"mp05_p2_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
WorkspaceSecurityError = mod.WorkspaceSecurityError
IdempotencyPayloadConflictError = mod.IdempotencyPayloadConflictError
BatchDeskCall = mod.BatchDeskCall
ConcurrentIdempotentSupportDesk = mod.ConcurrentIdempotentSupportDesk


def test_workspace_blocks_traversal_sibling_prefix_and_symlinks(tmp_path: Path) -> None:
    ws = tmp_path / "desk_ws"
    ws.mkdir()
    sibling = tmp_path / "desk_ws_secrets"
    sibling.mkdir()
    (sibling / "secret.txt").write_text("API_SECRET", encoding="utf-8")
    outside = tmp_path / "outside.log"
    outside.write_text("ROOT_LOG", encoding="utf-8")
    (ws / "link_out").symlink_to(outside)

    desk = ConcurrentIdempotentSupportDesk(ws)
    with pytest.raises(WorkspaceSecurityError):
        desk.read_attachment("../desk_ws_secrets/secret.txt")
    with pytest.raises(WorkspaceSecurityError):
        desk.read_attachment("link_out")
    with pytest.raises(WorkspaceSecurityError):
        desk.write_attachment(".", "boom")
    with pytest.raises(WorkspaceSecurityError):
        desk.safe_resolve_attachment("a.txt\x00.log")


def test_read_dedup_and_write_epoch_invalidation(tmp_path: Path) -> None:
    ws = tmp_path / "desk"
    ws.mkdir()
    desk = ConcurrentIdempotentSupportDesk(ws)

    desk.write_attachment("notes/ticket_1.txt", "status=open")
    epoch_after_init_write = desk.current_epoch
    assert desk.read_attachment("notes/ticket_1.txt") == "status=open"
    assert desk.read_io_count == 1
    assert desk.read_attachment("notes/ticket_1.txt") == "status=open"
    assert desk.read_io_count == 1  # cached read hit!

    desk.write_attachment("notes/ticket_1.txt", "status=closed")
    assert desk.current_epoch > epoch_after_init_write
    assert desk.read_attachment("notes/ticket_1.txt") == "status=closed"
    assert desk.read_io_count == 2


def test_idempotent_refund_replays_safely_and_blocks_payload_conflict(tmp_path: Path) -> None:
    desk = ConcurrentIdempotentSupportDesk(tmp_path, initial_charges={"CHG-1": 1000})

    first = desk.refund_charge_idempotent(
        charge_id="CHG-1", amount_cents=400, idempotency_key="idem-a"
    )
    second = desk.refund_charge_idempotent(
        charge_id="CHG-1", amount_cents=400, idempotency_key="idem-a"
    )
    assert first["replayed"] is False and second["replayed"] is True
    assert desk.get_refund_total("CHG-1") == 400

    with pytest.raises(IdempotencyPayloadConflictError):
        desk.refund_charge_idempotent(
            charge_id="CHG-1", amount_cents=900, idempotency_key="idem-a"
        )
    assert desk.get_refund_total("CHG-1") == 400


def test_concurrent_threads_sharing_idempotency_key_refund_at_most_once(tmp_path: Path) -> None:
    desk = ConcurrentIdempotentSupportDesk(tmp_path, initial_charges={"CHG-9": 5000})

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [
            pool.submit(
                desk.refund_charge_idempotent,
                charge_id="CHG-9",
                amount_cents=1500,
                idempotency_key="k-race",
            )
            for _ in range(6)
        ]
        results = [f.result() for f in futs]

    assert desk.get_refund_total("CHG-9") == 1500
    assert sum(1 for r in results if not r["replayed"]) == 1
    assert sum(1 for r in results if r["replayed"]) == 5


def test_refund_validation_and_transient_error_do_not_poison_key(tmp_path: Path) -> None:
    desk = ConcurrentIdempotentSupportDesk(tmp_path, initial_charges={"CHG-2": 500})
    with pytest.raises(ValueError):
        desk.refund_charge_idempotent(charge_id="CHG-2", amount_cents=999, idempotency_key="k-ok")
    # Same key succeeds once a valid amount is passed
    ok = desk.refund_charge_idempotent(charge_id="CHG-2", amount_cents=300, idempotency_key="k-ok")
    assert not ok["replayed"] and desk.get_refund_total("CHG-2") == 300


def test_bounded_search_round_robin_enforces_max_chars_and_file_diversity(tmp_path: Path) -> None:
    ws = tmp_path / "logs"
    ws.mkdir()
    desk = ConcurrentIdempotentSupportDesk(ws)
    desk.write_attachment(
        "a_noisy.log",
        "\n".join(f"ERROR line {i} timeout retry fail" for i in range(40)),
    )
    desk.write_attachment("z_auth.log", "ERROR jwt verification fail on token")

    reply = desk.search_attachments_bounded("ERROR", max_chars=220)
    assert len(reply) <= 220
    assert "a_noisy.log" in reply
    assert "z_auth.log" in reply
    assert "truncated" in reply


async def test_parallel_batch_isolates_timeouts_conflicts_and_preserves_order(tmp_path: Path) -> None:
    desk = ConcurrentIdempotentSupportDesk(tmp_path, initial_charges={"CHG-5": 2000})
    desk.write_attachment("a.txt", "hello")
    desk.read_attachment("a.txt")  # warm cache

    async def slow_erp(args: Mapping[str, Any]) -> str:
        await asyncio.sleep(0.4)
        return "too slow"

    async def fast_ping(args: Mapping[str, Any]) -> str:
        await asyncio.sleep(0.02)
        return "pong"

    calls = [
        BatchDeskCall("c0", "read_attachment", {"rel_path": "a.txt"}, read_only=True),
        BatchDeskCall("c1", "slow_erp", {}),
        BatchDeskCall("c2", "fast_ping", {}),
        BatchDeskCall("c3", "refund_charge", {"charge_id": "CHG-5", "amount_cents": 500}, idempotency_key="b-1"),
        BatchDeskCall("c4", "refund_charge", {"charge_id": "CHG-5", "amount_cents": 900}, idempotency_key="b-1"),
        BatchDeskCall("c5", "read_attachment", {"rel_path": "../secret.txt"}, read_only=True),
    ]
    t0 = time.monotonic()
    outcomes = await desk.execute_parallel_batch(
        calls,
        async_handlers={"slow_erp": slow_erp, "fast_ping": fast_ping},
        timeout_s=0.08,
        max_concurrency=4,
    )
    elapsed = time.monotonic() - t0

    assert elapsed < 0.25
    assert [o.call_id for o in outcomes] == ["c0", "c1", "c2", "c3", "c4", "c5"]
    assert outcomes[0].status == "ok" and outcomes[0].dedup_cache_hit is True
    assert outcomes[1].status == "timeout"
    assert outcomes[2].status == "ok" and outcomes[2].output == "pong"
    assert outcomes[3].status == "ok" and outcomes[3].replayed_idempotent is False
    assert outcomes[4].status == "conflict"
    assert outcomes[5].status == "error" and "WorkspaceSecurityError" in (outcomes[5].error or "")


async def test_parallel_batch_concurrency_cap_and_error_guards(tmp_path: Path) -> None:
    desk = ConcurrentIdempotentSupportDesk(tmp_path)
    active = 0
    peak = 0

    async def tracked(args: Mapping[str, Any]) -> int:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.02)
        active -= 1
        return 1

    calls = [BatchDeskCall(f"id_{i}", "tracked") for i in range(6)]
    out = await desk.execute_parallel_batch(calls, {"tracked": tracked}, timeout_s=0.5, max_concurrency=2)
    assert len(out) == 6 and peak <= 2
    assert await desk.execute_parallel_batch([]) == []

    with pytest.raises(ValueError):
        await desk.execute_parallel_batch(calls, timeout_s=0.0)
    with pytest.raises(ValueError):
        desk.search_attachments_bounded("  ")
    with pytest.raises(ValueError):
        desk.search_attachments_bounded("x", max_chars=0)


def test_nested_attachment_write_and_missing_search_match(tmp_path: Path) -> None:
    ws = tmp_path / "nested_ws"
    ws.mkdir()
    desk = ConcurrentIdempotentSupportDesk(ws)
    rel = desk.write_attachment("2026/q1/../q1/audit.log", "all quiet")
    assert rel == "2026/q1/audit.log"
    assert desk.read_attachment("2026/q1/audit.log") == "all quiet"
    assert "No attachment" in desk.search_attachments_bounded("NON_EXISTENT_NEEDLE", max_chars=100)


async def test_batch_isolates_missing_idempotency_key_and_unknown_tool(tmp_path: Path) -> None:
    desk = ConcurrentIdempotentSupportDesk(tmp_path, initial_charges={"CHG-1": 1000})
    calls = [
        BatchDeskCall("c_nokey", "refund_charge", {"charge_id": "CHG-1", "amount_cents": 100}, idempotency_key=None),
        BatchDeskCall("c_unk", "nonexistent_tool", {}),
        BatchDeskCall("c_nf", "read_attachment", {"rel_path": "missing.txt"}, read_only=True),
    ]
    outcomes = await desk.execute_parallel_batch(calls)
    assert [o.status for o in outcomes] == ["error", "error", "error"]
    assert "idempotency_key" in (outcomes[0].error or "")
    assert "KeyError" in (outcomes[1].error or "")
    assert "FileNotFoundError" in (outcomes[2].error or "")


def test_negative_or_bool_amount_rejected_before_mutating_ledger(tmp_path: Path) -> None:
    desk = ConcurrentIdempotentSupportDesk(tmp_path, initial_charges={"CHG-1": 1000})
    with pytest.raises(ValueError):
        desk.refund_charge_idempotent(charge_id="CHG-1", amount_cents=True, idempotency_key="b")
    with pytest.raises(ValueError):
        desk.refund_charge_idempotent(charge_id="CHG-1", amount_cents=-5, idempotency_key="c")
    assert desk.get_refund_total("CHG-1") == 0


def test_bounded_search_handles_oversized_single_line_within_tiny_limit(tmp_path: Path) -> None:
    ws = tmp_path / "tiny_ws"
    ws.mkdir()
    desk = ConcurrentIdempotentSupportDesk(ws)
    desk.write_attachment("big.log", "ERROR " + "x" * 500)
    res = desk.search_attachments_bounded("ERROR", max_chars=25)
    assert len(res) <= 25
