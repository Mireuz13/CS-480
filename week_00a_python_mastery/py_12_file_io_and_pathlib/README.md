# `py_12` — I/O Seguro con `pathlib`, Anti-Traversal y Escrituras Atómicas (`py_12_file_io_and_pathlib`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Blindar herramientas de archivos contra *path traversal* (`../`, rutas absolutas externas y *symlinks* salientes) usando `Path.resolve().is_relative_to()`, y garantizar escrituras atómicas mediante archivos temporales en el mismo directorio + `os.fsync` + `os.replace`.

## ¿Qué se rompe en producción sin esto?
Un agente de código o MCP tool con `base / user_path` sin validar permite que un prompt malicioso lea `/etc/passwd` vía `../../etc/passwd`, `/etc/passwd` absoluto o un *symlink* dentro del repo que apunte hacia afuera. Además, un `target.write_text(content)` directo trunca el archivo antes de terminar de escribir: si el proceso falla a mitad o se queda sin disco, el archivo de estado/configuración queda corrupto a la mitad.

```text
  base_dir + user_path ──► resolve_safe_path() ──► .resolve().is_relative_to(base.resolve())
                                │                        │
                     [escapa base_dir]            [dentro de base_dir]
                                ▼                        ▼
                         PermissionError         atomic_write_text()
                                                 1. NamedTemporaryFile(dir=target.parent, delete=False)
                                                 2. write + flush + os.fsync(fd)
                                                 3. os.replace(tmp, target)  [o unlink tmp en finally]
```

## Contrato de Funciones (`starter.py`)

1. `resolve_safe_path(base_dir: Path | str, user_path: Path | str) -> Path`
   - Lanza `ValueError` si `user_path` está vacío o contiene bytes nulos (`"\x00"`).
   - Canoniza `base = Path(base_dir).resolve()` y `target = (base / Path(user_path)).resolve()`.
   - Si `not target.is_relative_to(base)`, lanza `PermissionError` (bloqueando `../`, rutas absolutas externas y *symlinks* que apunten fuera de `base_dir`).
   - Retorna el `Path` resuelto.

2. `atomic_write_text(target: Path | str, content: str, *, encoding: str = "utf-8", create_parents: bool = False) -> Path`
   - Si `target` ya existe y es un directorio, lanza `IsADirectoryError`.
   - Si `create_parents=True`, crea directorios padre con `mkdir(parents=True, exist_ok=True)`; si `False` y el padre no existe, lanza `FileNotFoundError`.
   - Crea un archivo temporal en el **mismo directorio** (`tempfile.NamedTemporaryFile(..., dir=target.parent, delete=False)`), escribe `content`, hace `flush()` + `os.fsync(fd)` y reemplaza atómicamente con `os.replace(tmp, target)`.
   - Si ocurre cualquier error antes o durante el reemplazo, limpia el archivo temporal en `finally:` y deja intacto cualquier archivo previo en `target`.

3. `safe_read_text(base_dir: Path | str, user_path: Path | str, *, encoding: str = "utf-8") -> str`
   - Resuelve con `resolve_safe_path` y retorna el contenido leído.

4. `safe_write_text(base_dir: Path | str, user_path: Path | str, content: str, *, encoding: str = "utf-8", create_parents: bool = False) -> Path`
   - Valida primero la ruta con `resolve_safe_path` (antes de crear ningún directorio padre), rechaza sobrescribir `base_dir` mismo (`IsADirectoryError`) y escribe atómicamente con `atomic_write_text`.

## Casos Borde que tu Código Debe Resistir
- Rutas con `../` múltiples que intentan escapar (`sub/../../secret.txt`) vs. rutas con `..` que regresan dentro del sandbox (`sub/../notes/ok.txt`, permitida).
- Rutas absolutas externas (`/etc/passwd`) vs. ruta absoluta dentro de `base_dir`.
- *Symlinks* dentro de `base_dir` apuntando a un directorio externo (incluso cuando se accede a un archivo aún inexistente bajo ese *symlink*, ej. `escape_link/new.txt`).
- Fallo a mitad de escritura (`UnicodeEncodeError` o fallo en `os.fsync` / `write`): el archivo destino original permanece intacto y no quedan archivos `.tmp` huérfanos en el directorio.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_12_file_io_and_pathlib/test_solution.py -v
```
