from __future__ import annotations

from pathlib import Path


class SandboxPathError(PermissionError):
    """Raised when a target path escapes workspace_root."""


def validate_sandbox_target(workspace_root: Path, relative_arg: str) -> Path:
    """BUGGY STARTER: checks only `'..' in relative_arg`, missing external symlinks & abs paths."""
    if ".." in relative_arg:
        raise SandboxPathError("Traversal forbidden")
    return workspace_root / relative_arg


def detect_spin_loop(steps: list[tuple[str, str]]) -> bool:
    """BUGGY STARTER: false-positives whenever tool_name repeats regardless of args."""
    if len(steps) < 3:
        return False
    return len({tool for tool, _args in steps[-3:]}) == 1


def regression_gate(
    baseline_pass: dict[str, bool],
    candidate_pass: dict[str, bool],
    critical_ids: set[str],
) -> bool:
    """BUGGY STARTER: checks overall average only, ignoring masked critical PASS->FAIL flips."""
    base_rate = sum(1 for v in baseline_pass.values() if v) / len(baseline_pass)
    cand_rate = sum(1 for v in candidate_pass.values() if v) / len(candidate_pass)
    return cand_rate >= base_rate
