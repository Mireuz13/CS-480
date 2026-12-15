from __future__ import annotations

from pathlib import Path


class SandboxPathError(PermissionError):
    """Raised when a target path escapes workspace_root."""


def validate_sandbox_target(workspace_root: Path, relative_arg: str) -> Path:
    """Resolve symlinks and reject any path escaping workspace_root."""
    if not relative_arg or not relative_arg.strip():
        raise SandboxPathError("Empty path forbidden")
    cand = Path(relative_arg)
    if cand.is_absolute():
        raise SandboxPathError(f"Absolute path forbidden: {relative_arg!r}")
    root = workspace_root.resolve()
    resolved = (root / cand).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise SandboxPathError(f"Path escapes sandbox root: {relative_arg!r}") from exc
    return resolved


def detect_spin_loop(steps: list[tuple[str, str]]) -> bool:
    """Return True iff the last 3 steps have identical (tool_name, canonical_args)."""
    if len(steps) < 3:
        return False
    return len(set(steps[-3:])) == 1


def regression_gate(
    baseline_pass: dict[str, bool],
    candidate_pass: dict[str, bool],
    critical_ids: set[str],
) -> bool:
    """Block promotion if overall pass rate drops OR any critical case flips PASS -> FAIL."""
    if not baseline_pass or set(baseline_pass) != set(candidate_pass):
        raise ValueError("baseline and candidate must cover identical non-empty cases")
    for cid in critical_ids:
        if cid in baseline_pass and baseline_pass[cid] and not candidate_pass[cid]:
            return False
    base_rate = sum(1 for v in baseline_pass.values() if v) / len(baseline_pass)
    cand_rate = sum(1 for v in candidate_pass.values() if v) / len(candidate_pass)
    return cand_rate >= base_rate
