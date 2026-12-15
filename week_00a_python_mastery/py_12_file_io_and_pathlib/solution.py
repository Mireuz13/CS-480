"""Solución de referencia para py_12: I/O Seguro con pathlib y Escrituras Atómicas."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def resolve_safe_path(base_dir: Path | str, user_path: Path | str) -> Path:
    """Resuelve `user_path` dentro de `base_dir` bloqueando path traversal y symlinks."""
    raw_user = str(user_path)
    if not raw_user or "\x00" in raw_user:
        raise ValueError(f"Invalid user_path: {user_path!r}")

    resolved_base = Path(base_dir).resolve()
    resolved_target = (resolved_base / Path(user_path)).resolve()

    if not resolved_target.is_relative_to(resolved_base):
        raise PermissionError(
            f"Path traversal blocked: {user_path!r} resolves outside {resolved_base}"
        )

    return resolved_target


def atomic_write_text(
    target: Path | str,
    content: str,
    *,
    encoding: str = "utf-8",
    create_parents: bool = False,
) -> Path:
    """Escribe `content` en `target` de forma atómica con temporal + fsync + os.replace."""
    target_path = Path(target)
    if target_path.exists() and target_path.is_dir():
        raise IsADirectoryError(f"Target path is a directory: {target_path}")

    parent = target_path.parent
    if create_parents:
        parent.mkdir(parents=True, exist_ok=True)
    elif not parent.exists():
        raise FileNotFoundError(f"Parent directory does not exist: {parent}")

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding=encoding,
            dir=parent,
            prefix=f".{target_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, target_path)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    return target_path


def safe_read_text(
    base_dir: Path | str,
    user_path: Path | str,
    *,
    encoding: str = "utf-8",
) -> str:
    """Lee texto de `user_path` solo si permanece dentro de `base_dir`."""
    resolved = resolve_safe_path(base_dir, user_path)
    return resolved.read_text(encoding=encoding)


def safe_write_text(
    base_dir: Path | str,
    user_path: Path | str,
    content: str,
    *,
    encoding: str = "utf-8",
    create_parents: bool = False,
) -> Path:
    """Resuelve `user_path` de forma segura y escribe `content` atómicamente."""
    resolved_base = Path(base_dir).resolve()
    resolved_target = resolve_safe_path(resolved_base, user_path)
    if resolved_target == resolved_base:
        raise IsADirectoryError(f"Cannot overwrite base directory itself: {resolved_base}")
    return atomic_write_text(
        resolved_target,
        content,
        encoding=encoding,
        create_parents=create_parents,
    )
