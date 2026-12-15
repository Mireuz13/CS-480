"""#54 — Confine File Tools Safely Inside Workspace Root."""

from __future__ import annotations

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
    raise NotImplementedError("Implement canonical workspace path resolution.")


def workspace_read_text(workspace_root: Path, rel_path: str, *, encoding: str = "utf-8") -> str:
    """Read a UTF-8 file strictly inside ``workspace_root``."""
    raise NotImplementedError("Implement confined file read tool.")


def workspace_write_text(
    workspace_root: Path,
    rel_path: str,
    content: str,
    *,
    encoding: str = "utf-8",
    create_parents: bool = True,
) -> Path:
    """Write text strictly inside ``workspace_root`` preventing root overwrite or escapes."""
    raise NotImplementedError("Implement confined file write tool.")


def workspace_list_files(workspace_root: Path, rel_dir: str = ".") -> list[str]:
    """List sorted POSIX relative file paths under ``rel_dir``, skipping escaping symlinks."""
    raise NotImplementedError("Implement confined workspace directory listing.")
