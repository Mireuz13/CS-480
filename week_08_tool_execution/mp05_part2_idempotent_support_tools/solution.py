"""MP5 Part 2: Concurrent, Idempotent & Workspace-Confined Support Desk Tools solution."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import threading
from collections import OrderedDict, deque
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal


class WorkspaceSecurityError(PermissionError):
    """Raised on path traversal, symlink escape, or root overwrite attempt."""


class IdempotencyPayloadConflictError(ValueError):
    """Raised when an idempotency key is replayed with distinct tool/arguments."""


@dataclass(frozen=True, slots=True)
class BatchDeskCall:
    """Async/sync support-desk call queued in a parallel batch."""

    call_id: str
    tool_name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    idempotency_key: str | None = None
    read_only: bool = False


@dataclass(frozen=True, slots=True)
class BatchDeskOutcome:
    """Per-call isolated outcome aligned 1-to-1 with BatchDeskCall order."""

    call_id: str
    tool_name: str
    status: Literal["ok", "timeout", "error", "conflict"]
    output: Any = None
    replayed_idempotent: bool = False
    dedup_cache_hit: bool = False
    error: str | None = None


@dataclass(frozen=True, slots=True)
class LogSearchHit:
    """Single support attachment or audit log search hit."""

    file_path: str
    line_no: int
    snippet: str


def _canonical_digest(tool_name: str, args: Mapping[str, Any]) -> str:
    canon = json.dumps(dict(args), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{tool_name}:{canon}".encode()).hexdigest()


class ConcurrentIdempotentSupportDesk:
    """Thread-safe, workspace-confined, idempotent support desk execution engine."""

    def __init__(
        self,
        workspace_root: Path,
        *,
        initial_charges: Mapping[str, int] | None = None,
    ) -> None:
        self._root = workspace_root.resolve()
        self._charges: dict[str, int] = dict(initial_charges or {})
        self._refunded: dict[str, int] = {cid: 0 for cid in self._charges}
        self._idem_store: dict[str, tuple[str, Any]] = {}
        self._read_cache: dict[str, str] = {}
        self._epoch = 0
        self._lock = threading.Lock()
        self.read_io_count = 0

    @property
    def current_epoch(self) -> int:
        return self._epoch

    def safe_resolve_attachment(self, rel_path: str) -> Path:
        """Confine attachment path strictly inside workspace_root blocking traversal & symlinks."""
        if not isinstance(rel_path, str) or not rel_path.strip():
            raise ValueError("rel_path must not be empty")
        if "\x00" in rel_path:
            raise WorkspaceSecurityError("Null byte forbidden in path")
        cleaned = rel_path.strip()
        p = Path(cleaned)
        if p.is_absolute():
            raise WorkspaceSecurityError(f"Absolute path forbidden: {cleaned!r}")
        resolved = (self._root / p).resolve()
        if not resolved.is_relative_to(self._root):
            raise WorkspaceSecurityError(f"Path {cleaned!r} escapes workspace {self._root}")
        if resolved == self._root:
            raise WorkspaceSecurityError("Direct operation on workspace root itself is forbidden")
        return resolved

    def read_attachment(self, rel_path: str) -> str:
        """Deduplicated confined read inside workspace_root."""
        resolved = self.safe_resolve_attachment(rel_path)
        key = str(resolved)
        with self._lock:
            if key in self._read_cache:
                return self._read_cache[key]
        if not resolved.is_file():
            raise FileNotFoundError(f"Attachment not found: {rel_path!r}")
        content = resolved.read_text(encoding="utf-8")
        with self._lock:
            self.read_io_count += 1
            self._read_cache[key] = content
        return content

    def write_attachment(self, rel_path: str, content: str) -> str:
        """Confined file write inside workspace_root that advances invalidation epoch."""
        resolved = self.safe_resolve_attachment(rel_path)
        raw_cand = self._root / rel_path.strip()
        if raw_cand.is_symlink() and not raw_cand.resolve().is_relative_to(self._root):
            raise WorkspaceSecurityError(f"Refusing write through escaping symlink: {rel_path!r}")
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(content, encoding="utf-8")
        with self._lock:
            self._epoch += 1
            self._read_cache.clear()
        return resolved.relative_to(self._root).as_posix()

    def search_attachments_bounded(self, pattern: str, *, max_chars: int = 400) -> str:
        """Search workspace attachments round-robin strictly bounded by max_chars."""
        if not isinstance(pattern, str) or not pattern.strip():
            raise ValueError("pattern must not be empty")
        if isinstance(max_chars, bool) or max_chars <= 0:
            raise ValueError("max_chars must be positive int")

        needle = pattern.strip().lower()
        grouped: OrderedDict[str, deque[LogSearchHit]] = OrderedDict()
        for root_str, dirs, files in os.walk(self._root, followlinks=False):
            rp = Path(root_str)
            dirs[:] = sorted(
                d for d in dirs if not (rp / d).is_symlink() or (rp / d).resolve().is_relative_to(self._root)
            )
            for fname in sorted(files):
                fp = rp / fname
                res = fp.resolve()
                if not res.is_relative_to(self._root):
                    continue
                rel = fp.relative_to(self._root).as_posix()
                for idx, line in enumerate(res.read_text(encoding="utf-8").splitlines(), start=1):
                    if needle in line.lower():
                        grouped.setdefault(rel, deque()).append(
                            LogSearchHit(rel, idx, " ".join(line.split()))
                        )

        if not grouped:
            return "No attachment matches."[:max_chars]

        stream: list[str] = []
        active = list(grouped.values())
        while active:
            nxt: list[deque[LogSearchHit]] = []
            for q in active:
                if q:
                    hit = q.popleft()
                    stream.append(f"{hit.file_path}:{hit.line_no}: {hit.snippet}")
                if q:
                    nxt.append(q)
            active = nxt

        full = "\n".join(stream)
        if len(full) <= max_chars:
            return full

        kept: list[str] = []
        for idx, line in enumerate(stream):
            rem = len(stream) - (idx + 1)
            footer = f"... [truncated: omitted {rem} matches]"
            cand = "\n".join(kept + [line]) + ("\n" + footer if rem > 0 else "")
            if len(cand) <= max_chars:
                kept.append(line)
            else:
                break
        if not kept:
            footer = f"... [truncated {len(stream)}]"
            return footer[:max_chars]
        rem = len(stream) - len(kept)
        return ("\n".join(kept) + f"\n... [truncated: omitted {rem} matches]")[:max_chars]

    def refund_charge_idempotent(
        self,
        *,
        charge_id: str,
        amount_cents: int,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Thread-safe at-most-once refund enforcing canonical payload equality per key."""
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key must not be empty")
        if isinstance(amount_cents, bool) or not isinstance(amount_cents, int) or amount_cents <= 0:
            raise ValueError("amount_cents must be positive integer")

        key = idempotency_key.strip()
        args = {"charge_id": charge_id, "amount_cents": amount_cents}
        digest = _canonical_digest("refund_charge", args)

        with self._lock:
            existing = self._idem_store.get(key)
            if existing is not None:
                stored_digest, stored_res = existing
                if stored_digest != digest:
                    raise IdempotencyPayloadConflictError(
                        f"Idempotency key {key!r} reused with mismatched refund arguments"
                    )
                return {**stored_res, "replayed": True}

            if charge_id not in self._charges:
                raise LookupError(f"Unknown charge {charge_id!r}")
            already = self._refunded.get(charge_id, 0)
            if already + amount_cents > self._charges[charge_id]:
                raise ValueError(f"Refund exceeds charge limit for {charge_id!r}")

            self._refunded[charge_id] = already + amount_cents
            payload = {
                "charge_id": charge_id,
                "refunded_cents": amount_cents,
                "total_refunded": self._refunded[charge_id],
                "replayed": False,
            }
            self._idem_store[key] = (digest, payload)
            return dict(payload)

    def get_refund_total(self, charge_id: str) -> int:
        """Return cumulative cents refunded for ``charge_id``."""
        with self._lock:
            return self._refunded.get(charge_id, 0)

    async def _run_batch_item(
        self,
        call: BatchDeskCall,
        async_handlers: Mapping[str, Callable[[Mapping[str, Any]], Awaitable[Any]]],
        semaphore: asyncio.Semaphore,
        timeout_s: float,
    ) -> BatchDeskOutcome:
        async def _invoke() -> BatchDeskOutcome:
            if call.tool_name in async_handlers:
                out = await async_handlers[call.tool_name](call.arguments)
                return BatchDeskOutcome(call.call_id, call.tool_name, "ok", output=out)

            if call.tool_name == "read_attachment":
                rel = str(call.arguments["rel_path"])
                resolved = str(self.safe_resolve_attachment(rel))
                with self._lock:
                    was_cached = resolved in self._read_cache
                txt = self.read_attachment(rel)
                return BatchDeskOutcome(
                    call.call_id,
                    call.tool_name,
                    "ok",
                    output=txt,
                    dedup_cache_hit=was_cached,
                )

            if call.tool_name == "write_attachment":
                written = self.write_attachment(
                    str(call.arguments["rel_path"]),
                    str(call.arguments["content"]),
                )
                return BatchDeskOutcome(call.call_id, call.tool_name, "ok", output=written)

            if call.tool_name == "refund_charge":
                if not call.idempotency_key:
                    raise ValueError("refund_charge requires idempotency_key")
                res = self.refund_charge_idempotent(
                    charge_id=str(call.arguments["charge_id"]),
                    amount_cents=call.arguments["amount_cents"],
                    idempotency_key=call.idempotency_key,
                )
                return BatchDeskOutcome(
                    call.call_id,
                    call.tool_name,
                    "ok",
                    output=res,
                    replayed_idempotent=bool(res["replayed"]),
                )

            raise KeyError(f"Unknown batch tool: {call.tool_name!r}")

        try:
            async with semaphore:
                return await asyncio.wait_for(_invoke(), timeout=timeout_s)
        except TimeoutError:
            return BatchDeskOutcome(
                call.call_id,
                call.tool_name,
                "timeout",
                error=f"{call.tool_name} exceeded {timeout_s:.3f}s",
            )
        except IdempotencyPayloadConflictError as exc:
            return BatchDeskOutcome(
                call.call_id,
                call.tool_name,
                "conflict",
                error=str(exc),
            )
        except Exception as exc:
            return BatchDeskOutcome(
                call.call_id,
                call.tool_name,
                "error",
                error=f"{type(exc).__name__}: {exc}",
            )

    async def execute_parallel_batch(
        self,
        calls: Sequence[BatchDeskCall],
        async_handlers: Mapping[str, Callable[[Mapping[str, Any]], Awaitable[Any]]] | None = None,
        *,
        timeout_s: float = 0.5,
        max_concurrency: int = 4,
    ) -> list[BatchDeskOutcome]:
        """Run mixed read/mutating calls concurrently with per-call timeouts and order fidelity."""
        if isinstance(timeout_s, bool) or not math.isfinite(timeout_s) or timeout_s <= 0.0:
            raise ValueError("timeout_s must be finite > 0")
        if isinstance(max_concurrency, bool) or max_concurrency <= 0:
            raise ValueError("max_concurrency must be positive int")
        if not calls:
            return []

        handlers = async_handlers or {}
        sem = asyncio.Semaphore(max_concurrency)
        results = await asyncio.gather(
            *(self._run_batch_item(call, handlers, sem, timeout_s) for call in calls)
        )
        return list(results)
