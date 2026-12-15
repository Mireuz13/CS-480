from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps093_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
VersionConflictError = mod.VersionConflictError
SharedScratchpad = mod.SharedScratchpad


def test_cas_detects_stale_version_conflict_and_defends_isolation() -> None:
    pad = SharedScratchpad()
    e1 = pad.compare_and_set("notes", 0, ["init"], writer_id="sup")
    assert e1.version == 1

    # External mutation of returned list must not corrupt internal store
    e1.value.append("tampered")
    assert pad.read("notes").value == ["init"]

    with pytest.raises(VersionConflictError):
        pad.compare_and_set("notes", 0, ["overwrite"], writer_id="stale")


async def test_concurrent_async_cas_retry_preserves_every_update() -> None:
    pad = SharedScratchpad()
    pad.compare_and_set("findings", 0, [], writer_id="init")

    async def writer(idx: int) -> None:
        async def transform(current: list[str] | None) -> list[str]:
            # Force concurrent interleaving between read and CAS commit
            await asyncio.sleep(0.002 * ((idx % 3) + 1))
            items = list(current or [])
            items.append(f"finding_{idx}")
            return items

        await pad.update_with_retry("findings", transform, writer_id=f"w_{idx}", max_retries=32)

    await asyncio.gather(*(writer(i) for i in range(10)))
    final = pad.read("findings")
    assert final is not None
    assert len(final.value) == 10
    assert set(final.value) == {f"finding_{i}" for i in range(10)}
    assert final.version == 11


def test_multithreaded_append_has_zero_lost_updates() -> None:
    pad = SharedScratchpad()

    def push(i: int) -> None:
        pad.append_list_item("items", i, writer_id=f"t_{i}")

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(push, range(40)))

    snap = pad.read("items")
    assert snap is not None
    assert len(snap.value) == 40
    assert set(snap.value) == set(range(40))
    assert snap.version == 40
