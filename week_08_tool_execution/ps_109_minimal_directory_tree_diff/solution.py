"""#109 — Minimal Directory Tree Diff Into Safe Ordered Edits reference solution."""

from __future__ import annotations

import posixpath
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


def _norm_rel(path: str) -> str:
    if not isinstance(path, str) or not path.strip():
        raise ValueError("Tree file path must not be empty")
    raw = path.strip().replace("\\", "/")
    if raw.startswith("/"):
        raise ValueError(f"Absolute path forbidden in relative tree: {path!r}")
    normed = posixpath.normpath(raw)
    if normed in (".", "..") or normed.startswith("../"):
        raise ValueError(f"Path traversal forbidden in relative tree: {path!r}")
    return normed


def _normalize_tree(tree: Mapping[str, str]) -> dict[str, str]:
    normalized = {_norm_rel(k): v for k, v in tree.items()}
    _check_no_prefix_collisions(normalized)
    return normalized


def _check_no_prefix_collisions(tree: Mapping[str, str]) -> None:
    paths = sorted(tree.keys())
    for idx, p in enumerate(paths):
        prefix = f"{p}/"
        for nxt in paths[idx + 1 :]:
            if nxt.startswith(prefix):
                raise ValueError(f"File path {p!r} collides with directory prefix of {nxt!r}")
            if not nxt.startswith(p):
                break


def compute_minimal_tree_diff(
    before: Mapping[str, str],
    after: Mapping[str, str],
) -> list[TreeEditOp]:
    """Compute minimal ordered ops (deletes deepest-first, then updates, then creates)."""
    src = _normalize_tree(before)
    dst = _normalize_tree(after)

    deleted_paths = sorted(
        (p for p in src if p not in dst),
        key=lambda p: (-p.count("/"), p),
    )
    updated_paths = sorted(
        p for p in src if p in dst and src[p] != dst[p]
    )
    created_paths = sorted(
        (p for p in dst if p not in src),
        key=lambda p: (p.count("/"), p),
    )

    ops: list[TreeEditOp] = []
    for p in deleted_paths:
        ops.append(TreeEditOp(op="delete_file", path=p, content=None))
    for p in updated_paths:
        ops.append(TreeEditOp(op="update_file", path=p, content=dst[p]))
    for p in created_paths:
        ops.append(TreeEditOp(op="create_file", path=p, content=dst[p]))
    return ops


def apply_tree_diff(
    tree: Mapping[str, str],
    ops: Sequence[TreeEditOp],
) -> dict[str, str]:
    """Apply ``ops`` sequentially enforcing file/directory path conflict invariants."""
    state = _normalize_tree(tree)

    for op in ops:
        p = _norm_rel(op.path)
        if op.op == "delete_file":
            if p not in state:
                raise FileNotFoundError(f"Cannot delete missing file {p!r}")
            del state[p]
        elif op.op == "update_file":
            if p not in state:
                raise FileNotFoundError(f"Cannot update missing file {p!r}")
            if op.content is None:
                raise ValueError(f"update_file for {p!r} requires non-None content")
            state[p] = op.content
        elif op.op == "create_file":
            if p in state:
                raise FileExistsError(f"Cannot create already existing file {p!r}")
            if op.content is None:
                raise ValueError(f"create_file for {p!r} requires non-None content")
            # Enforce file vs parent-directory conflict just like a real OS filesystem!
            parts = p.split("/")
            for i in range(1, len(parts)):
                ancestor = "/".join(parts[:i])
                if ancestor in state:
                    raise FileExistsError(
                        f"Parent directory {ancestor!r} collides with existing file while creating {p!r}"
                    )
            prefix = f"{p}/"
            if any(existing.startswith(prefix) for existing in state):
                raise IsADirectoryError(
                    f"Cannot create file {p!r}: path exists as directory"
                )
            state[p] = op.content
        else:
            raise ValueError(f"Unknown op type: {op.op!r}")
    return state
