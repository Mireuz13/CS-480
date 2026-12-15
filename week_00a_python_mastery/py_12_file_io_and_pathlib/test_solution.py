"""Suite determinista pytest para py_12: I/O Seguro con pathlib y Escrituras Atómicas.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
resolve_safe_path = mod.resolve_safe_path
atomic_write_text = mod.atomic_write_text
safe_read_text = mod.safe_read_text
safe_write_text = mod.safe_write_text


def test_resolve_safe_path_allows_nested_and_internal_normalized_paths(tmp_path: Path) -> None:
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()

    resolved = resolve_safe_path(sandbox, "notes/sub/../todo.txt")
    assert resolved == sandbox.resolve() / "notes" / "todo.txt"

    inside_abs = sandbox / "data.json"
    assert resolve_safe_path(sandbox, inside_abs) == inside_abs.resolve()


@pytest.mark.parametrize(
    "malicious_path",
    [
        "../outside.txt",
        "sub/../../outside.txt",
        "/etc/passwd",
        "/tmp/totally_unrelated.txt",
    ],
)
def test_resolve_safe_path_blocks_traversal_and_external_absolute_paths(
    tmp_path: Path,
    malicious_path: str,
) -> None:
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()

    with pytest.raises(PermissionError):
        resolve_safe_path(sandbox, malicious_path)


def test_resolve_safe_path_blocks_escaping_symlinks_even_for_new_children(tmp_path: Path) -> None:
    sandbox = tmp_path / "sandbox"
    outside = tmp_path / "outside"
    sandbox.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("top-secret", encoding="utf-8")

    escape_link = sandbox / "escape_dir"
    escape_link.symlink_to(outside, target_is_directory=True)

    with pytest.raises(PermissionError):
        resolve_safe_path(sandbox, "escape_dir/secret.txt")

    with pytest.raises(PermissionError):
        resolve_safe_path(sandbox, "escape_dir/new_nested/evil.txt")


def test_resolve_safe_path_rejects_empty_and_null_byte_paths(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        resolve_safe_path(tmp_path, "")

    with pytest.raises(ValueError):
        resolve_safe_path(tmp_path, "notes\x00.txt")


def test_atomic_write_text_creates_and_overwrites_without_leaving_temp_files(tmp_path: Path) -> None:
    target = tmp_path / "state.json"
    written = atomic_write_text(target, '{"step": 1}\n')
    assert written == target
    assert target.read_text(encoding="utf-8") == '{"step": 1}\n'

    atomic_write_text(target, '{"step": 2}\n')
    assert target.read_text(encoding="utf-8") == '{"step": 2}\n'

    # No deben quedar archivos temporales .tmp en el directorio
    leftover = [p.name for p in tmp_path.iterdir()]
    assert leftover == ["state.json"]


def test_atomic_write_text_preserves_original_and_cleans_tmp_on_write_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "config.txt"
    target.write_text("original-valid-content", encoding="utf-8")

    # Simula un fallo en fsync justo antes del os.replace atómico
    def failing_fsync(_fd: int) -> None:
        raise OSError("Simulated disk I/O failure during fsync")

    monkeypatch.setattr(os, "fsync", failing_fsync)

    with pytest.raises(OSError, match="Simulated disk I/O failure"):
        atomic_write_text(target, "corrupted-half-write")

    # El contenido previo debe seguir intacto y sin temporales huérfanos
    assert target.read_text(encoding="utf-8") == "original-valid-content"
    assert [p.name for p in tmp_path.iterdir()] == ["config.txt"]


def test_atomic_write_text_preserves_original_on_encoding_error(tmp_path: Path) -> None:
    target = tmp_path / "ascii.txt"
    target.write_text("healthy", encoding="ascii")

    with pytest.raises(UnicodeEncodeError):
        atomic_write_text(target, "texto con ñ y emoji 🚀", encoding="ascii")

    assert target.read_text(encoding="ascii") == "healthy"
    assert [p.name for p in tmp_path.iterdir()] == ["ascii.txt"]


def test_safe_write_and_read_text_enforces_sandbox_before_mkdir(tmp_path: Path) -> None:
    sandbox = tmp_path / "sandbox"
    outside = tmp_path / "outside"
    sandbox.mkdir()
    outside.mkdir()
    (sandbox / "link_out").symlink_to(outside, target_is_directory=True)

    # No debe crear el directorio `blocked_dir` fuera del sandbox
    with pytest.raises(PermissionError):
        safe_write_text(sandbox, "link_out/blocked_dir/pwn.txt", "nope", create_parents=True)
    assert not (outside / "blocked_dir").exists()

    with pytest.raises(IsADirectoryError):
        safe_write_text(sandbox, ".", "overwrite base")

    written = safe_write_text(sandbox, "nested/output.txt", "hola mundo", create_parents=True)
    assert written == sandbox.resolve() / "nested" / "output.txt"
    assert safe_read_text(sandbox, "nested/output.txt") == "hola mundo"
