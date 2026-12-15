"""#54 — Confine File Tools Safely Inside Workspace Root solution."""

from __future__ import annotations

import os
from pathlib import Path


class WorkspaceEscapeError(PermissionError):
    """Raised when a path escapes or attempts to mutate outside workspace_root."""


def resolve_workspace_path(
    workspace_root: Path,
    rel_path: str,
    *,
    allow_root: bool = False,
) -> Path:
    """Resolve ``rel_path`` under ``workspace_root``, blocking traversal and symlink escapes."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError("rel_path must be a non-empty string")
    if "\x00" in rel_path:
        raise WorkspaceEscapeError("Null byte is forbidden in workspace path")

    cleaned = rel_path.strip()
    candidate_input = Path(cleaned)
    if candidate_input.is_absolute():
        raise WorkspaceEscapeError(f"Absolute path outside workspace contract: {cleaned!r}")

    resolved_root = workspace_root.resolve()
    resolved_target = (resolved_root / candidate_input).resolve()

    if not resolved_target.is_relative_to(resolved_root):
        raise WorkspaceEscapeError(
            f"Path {cleaned!r} resolves outside workspace root {resolved_root}"
        )
    if not allow_root and resolved_target == resolved_root:
        raise WorkspaceEscapeError("Direct mutation or read on workspace root itself is forbidden")
    return resolved_target


def workspace_read_text(workspace_root: Path, rel_path: str, *, encoding: str = "utf-8") -> str:
    """Read a UTF-8 file strictly inside ``workspace_root``."""
    target = resolve_workspace_path(workspace_root, rel_path, allow_root=False)
    if not target.is_file():
        raise FileNotFoundError(f"Workspace file does not exist: {rel_path!r}")
    return target.read_text(encoding=encoding)


def workspace_write_text(
    workspace_root: Path,
    rel_path: str,
    content: str,
    *,
    encoding: str = "utf-8",
    create_parents: bool = True,
) -> Path:
    """Write text strictly inside ``workspace_root`` preventing root overwrite or escapes."""
    target = resolve_workspace_path(workspace_root, rel_path, allow_root=False)
    # Also ensure an existing target symlink didn't sneak in
    raw_candidate = workspace_root.resolve() / rel_path.strip()
    if raw_candidate.is_symlink() and not raw_candidate.resolve().is_relative_to(workspace_root.resolve()):
        raise WorkspaceEscapeError(f"Refusing write through escaping symlink: {rel_path!r}")

    if create_parents:
        target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding=encoding)
    return target


def workspace_list_files(workspace_root: Path, rel_dir: str = ".") -> list[str]:
    """List sorted POSIX relative file paths under ``rel_dir``, skipping escaping symlinks."""
    resolved_root = workspace_root.resolve()
    target_dir = resolve_workspace_path(workspace_root, rel_dir, allow_root=True)
    if not target_dir.is_dir():
        raise NotADirectoryError(f"Not a workspace directory: {rel_dir!r}")

    files: list[str] = []
    for root_str, dir_names, file_names in os.walk(target_dir, followlinks=False):
        root_path = Path(root_str)
        # Prune symlinks pointing outside workspace
        safe_dirs: list[str] = []
        for d in dir_names:
            dp = root_path / d
            if dp.is_symlink() and not dp.resolve().is_relative_to(resolved_root):
                continue
            safe_dirs.append(d)
        dir_names[:] = safe_dirs

        for fname in file_names:
            fp = root_path / fname
            resolved_fp = fp.resolve()
            if not resolved_fp.is_relative_to(resolved_root):
                continue
            files.append(fp.relative_to(resolved_root).as_posix())

    files.sort()
    return files
