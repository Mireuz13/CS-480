"""#109 — Minimal Directory Tree Diff Into Safe Ordered Edits."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

EditOpType = Literal["delete_file", "update_file", "create_file"]


@dataclass(frozen=True, slots=True)
class TreeEditOp:
    """Single minimal filesystem edit operation."""

    op: EditOpType
    path: str
    content: str | None = None


def compute_minimal_tree_diff(
    before: Mapping[str, str],
    after: Mapping[str, str],
) -> list[TreeEditOp]:
    """Compute minimal ordered ops (deletes deepest-first, then updates, then creates)."""
    raise NotImplementedError("Implement minimal topology-safe directory tree diff.")


def apply_tree_diff(
    tree: Mapping[str, str],
    ops: Sequence[TreeEditOp],
) -> dict[str, str]:
    """Apply ``ops`` sequentially enforcing file/directory path conflict invariants."""
    raise NotImplementedError("Implement virtual tree edit applier validating path conflicts.")
