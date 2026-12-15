"""Tests for #107 — Deduplicate Repeated Model Tool Calls."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module() -> ModuleType:
    target = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"ps_107_target_{target.removesuffix('.py')}"
    spec = importlib.util.spec_from_file_location(module_name, _DIR / target)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ToolCallDeduplicator = mod.ToolCallDeduplicator
canonical_call_signature = mod.canonical_call_signature


def test_read_write_read_sequence_matches_slide5_invalidation() -> None:
    """Slide 5 sanity check: read->read(hit)->write(inval)->read(fresh)."""
    dedup = ToolCallDeduplicator()
    files = {"config.json": '{"retries": 2}'}
    read_calls = 0

    def read_file(args: Mapping[str, Any]) -> str:
        nonlocal read_calls
        read_calls += 1
        return files[str(args["path"])]

    def write_file(args: Mapping[str, Any]) -> str:
        files[str(args["path"])] = str(args["content"])
        return "ok"

    r1 = dedup.call("read_file", {"path": "config.json", "mode": "utf8"}, read_file, read_only=True)
    # Reordered keys should still hit cache!
    r2 = dedup.call("read_file", {"mode": "utf8", "path": "config.json"}, read_file, read_only=True)
    assert not r1.cache_hit and r1.output == '{"retries": 2}'
    assert r2.cache_hit and r2.output == '{"retries": 2}'
    assert read_calls == 1

    w = dedup.call(
        "write_file",
        {"path": "config.json", "content": '{"retries": 5}'},
        write_file,
        read_only=False,
    )
    assert w.invalidated_epoch is True and not w.cache_hit and dedup.current_epoch == 1

    r4 = dedup.call("read_file", {"path": "config.json", "mode": "utf8"}, read_file, read_only=True)
    assert not r4.cache_hit
    assert r4.output == '{"retries": 5}'
    assert read_calls == 2


def test_mutating_calls_are_never_skipped_as_cache_hits() -> None:
    dedup = ToolCallDeduplicator()
    counter = 0

    def append_log(args: Mapping[str, Any]) -> int:
        nonlocal counter
        counter += 1
        return counter

    a = dedup.call("append_log", {"msg": "ping"}, append_log, read_only=False)
    b = dedup.call("append_log", {"msg": "ping"}, append_log, read_only=False)
    assert not a.cache_hit and not b.cache_hit
    assert (a.output, b.output) == (1, 2)


def test_eviction_and_validation() -> None:
    dedup = ToolCallDeduplicator(max_cached_entries=2)
    calls = 0

    def fn(args: Mapping[str, Any]) -> Any:
        nonlocal calls
        calls += 1
        return args["x"]

    dedup.call("r", {"x": 1}, fn)
    dedup.call("r", {"x": 2}, fn)
    dedup.call("r", {"x": 3}, fn)  # evicts x=1
    res_evicted = dedup.call("r", {"x": 1}, fn)
    assert not res_evicted.cache_hit
    assert calls == 4

    with pytest.raises(ValueError):
        ToolCallDeduplicator(max_cached_entries=0)
    with pytest.raises(ValueError):
        canonical_call_signature("  ", {})
