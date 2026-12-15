"""py_12: I/O Seguro con pathlib, Anti-Traversal y Escrituras Atómicas (py_12_file_io_and_pathlib).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa las operaciones seguras de sistema de archivos respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_12_file_io_and_pathlib/test_solution.py -v
"""
from __future__ import annotations

from pathlib import Path


def resolve_safe_path(base_dir: Path | str, user_path: Path | str) -> Path:
    """Resuelve `user_path` dentro de `base_dir` bloqueando cualquier path traversal.

    Reglas:
    - Lanza `ValueError` si `user_path` está vacío (`""`) o contiene `\\x00`.
    - Resuelve tanto `base_dir` como el destino con `.resolve()` para seguir symlinks
      y normalizar segmentos `..`.
    - Verifica `.is_relative_to(...)`; si escapa de `base_dir` (por `../`, ruta absoluta
      externa o symlink saliente), lanza `PermissionError`.

    Args:
        base_dir: Directorio raíz permitido (sandbox).
        user_path: Ruta proporcionada por el usuario o LLM.

    Returns:
        `Path` canónico y seguro contenido en `base_dir`.
    """
    raise NotImplementedError("TODO: Implementa resolve_safe_path en starter.py")


def atomic_write_text(
    target: Path | str,
    content: str,
    *,
    encoding: str = "utf-8",
    create_parents: bool = False,
) -> Path:
    """Escribe `content` en `target` de forma atómica usando temporal + fsync + os.replace.

    Reglas:
    - Si `target` es un directorio existente, lanza `IsADirectoryError`.
    - Si `create_parents=True`, crea los padres antes de escribir; si `False` y no existe
      `target.parent`, lanza `FileNotFoundError`.
    - Crea el archivo temporal en el mismo directorio (`dir=target.parent`, `delete=False`)
      para garantizar que `os.replace` sea atómico en el mismo filesystem.
    - Ejecuta `flush()` y `os.fsync(fd)` antes de cerrar y llamar `os.replace`.
    - Ante cualquier error antes del reemplazo, borra el archivo temporal en `finally:`
      sin corromper el archivo destino existente.

    Args:
        target: Ruta del archivo destino.
        content: Contenido textual a escribir.
        encoding: Codificación de texto (por defecto `"utf-8"`).
        create_parents: Si `True`, crea directorios intermedios faltantes.

    Returns:
        `Path` del archivo escrito.
    """
    raise NotImplementedError("TODO: Implementa atomic_write_text en starter.py")


def safe_read_text(
    base_dir: Path | str,
    user_path: Path | str,
    *,
    encoding: str = "utf-8",
) -> str:
    """Lee un archivo resolviendo `user_path` de forma segura dentro de `base_dir`."""
    raise NotImplementedError("TODO: Implementa safe_read_text en starter.py")


def safe_write_text(
    base_dir: Path | str,
    user_path: Path | str,
    content: str,
    *,
    encoding: str = "utf-8",
    create_parents: bool = False,
) -> Path:
    """Valida `user_path` dentro de `base_dir` y escribe atómicamente `content`.

    Debe validar `resolve_safe_path` ANTES de crear cualquier directorio padre y lanzar
    `IsADirectoryError` si la ruta resuelta coincide con `base_dir` mismo.
    """
    raise NotImplementedError("TODO: Implementa safe_write_text en starter.py")
