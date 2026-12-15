# PS-055 · Sandbox the Shell Tool (`sandbox_shell_tool`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Exponer un terminal libre (`subprocess.run(cmd, shell=True)`) a un agente compromete el host entero con un solo `;`, symlink a `/etc/passwd`, o volcado de `os.environ` con credenciales.

## Contrato Técnico
Implementa `SandboxedShell` en `starter.py`:
1. `validate_command(command: str) -> list[str]`:
   - Rechaza comandos vacíos o metacaracteres shell (`;`, `&`, `|`, `` ` ``, `$`, `>`, `<`, `\n`, `\r`).
   - Parsea con `shlex.split` (`shell=False`).
   - Rechaza ejecutables con rutas (`/bin/cat`), flags peligrosos (`-exec`, `-execdir`, `-delete`, `-ok`), y exige que `argv[0]` pertenezca a `allowed_commands`.
   - Para todo argumento no-flag que represente ruta, resuelve `(workspace_root / arg).resolve()` y verifica confinamiento estricto dentro de `workspace_root.resolve()` (bloqueando `../` y symlinks externos!).
2. `run(command: str, *, timeout_seconds: float = 2.0, max_output_bytes: int = 4096) -> ShellExecutionResult`:
   Ejecuta con `shell=False`, `cwd=workspace_root`, entorno mínimo limpio (sin secretos heredados de `os.environ`), truncando `stdout`/`stderr` a `max_output_bytes`.
