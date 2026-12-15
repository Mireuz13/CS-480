# Sesión 04 — Sandboxing de Ejecución Shell y Listas Blancas de Comandos

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_055_sandbox_shell_tool`, `minilab_12_stdio_sandboxed_mcp`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Le das a tu agente una herramienta `run_shell(command)` usando:
`subprocess.run(command, shell=True)` junto a una lista negra ingenua (`if "rm -rf" in command: block()`).
Un atacante (o alucinación) envía:
- `ls status; cat /etc/passwd` -> encadenamiento con `;` / `&&` / `|` / `$(...)`.
- `r""m -r""f /workspace` o `/bin/rm -rf` -> evade la lista negra en 1 segundo.
- Un symlink `docs/link -> /etc/shadow` dentro del workspace -> evade un check textual simple que no usa `.resolve()`.

---

## Slide 2 (Min 2–8) · Modelo mental visual: Defensa en Profundidad del Sandbox

```mermaid
flowchart TD
    CMD["Command string / argv"] --> PARSE["1. Rechazar metacaracteres shell y parsear con shlex.split (shell=False OBLIGATORIO)"]
    PARSE --> ALLOW{"2. ¿Binario base en ALLOWLIST explícita?\n(ej. ls, cat, grep, pwd, wc, head, tail)"}
    ALLOW -- "No" --> DENY1["Rechazar: comando no permitido"]
    ALLOW -- "Sí" --> FLAGS["3. Validar flags permitidos (no -exec en find, no env/python -c)"]
    FLAGS --> PATHS["4. Confinar argumentos de ruta: Path.resolve().relative_to(workspace_root)"]
    PATHS --> EXEC["5. Ejecutar sin shell: subprocess.run(argv, shell=False, cwd=workspace_root, env=clean_env, timeout=T)"]
    EXEC --> CAP["6. Truncar stdout/stderr a max_output_bytes"]
```

**Tres reglas absolutas:**
1. **Allowlist, nunca Blocklist.** Solo autoriza explícitamente un conjunto pequeño de comandos seguros de solo lectura/utilidad acotada.
2. **Siempre `shell=False` con lista `argv` (`shlex.split`).** Cero pipes `|`, cero redirecciones `>`, cero sustitución `` `...` `` o `$(...)`, cero `;` o `&&`.
3. **Confinamiento real tras `.resolve()`:** bloquea `..`, rutas absolutas externas y symlinks que apunten fuera de `workspace_root`.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Inspección léxica inicial (`ps_055`):** rechazar metacaracteres de shell (`;`, `&`, `|`, `` ` ``, `$`, `>`, `<`, `\n`) antes o al tokenizar con `shlex.split`.
2. **Validación del ejecutable base:** extraer `Path(argv[0]).name` (o prohibir barras en `argv[0]` para impedir `/usr/bin/env`) y comprobar pertenencia estricta a `ALLOWED_COMMANDS`. Rechazar subshells ocultos (`python -c`, `bash -c`, `find -exec`).
3. **Confinamiento de rutas (`resolve`):** para todo argumento que no empiece por `-` y represente ruta/archivo (o cuando comando accede a archivos), resolver `(workspace / arg).resolve()` asegurando `.relative_to(workspace.resolve())`.
4. **Entorno limpio + límites (`minilab_12`):** ejecutar con `env={"PATH": ...}` mínimo (sin secretos `OPENAI_API_KEY` filtrados al proceso hijo!), `timeout_seconds` corto y tope de salida. Finalmente envolverlo detrás de un **servidor y cliente MCP sobre stdio**!

> **Estudiante IA Escéptico:** *"Si paso `shell=False` a `subprocess.run(['ls', 'foo; rm -rf /'])`, ¿ya no hay inyección de comandos aunque deje pasar `';'`?"*
> **Profesor Senior:** *"Con `shell=False`, `foo; rm -rf /` no ejecuta `rm`, pero otros binarios permitidos siguen teniendo flags peligrosos (`find . -exec ...`, `git diff --ext-diff`, rutas con `../../etc/passwd` o lectura de `.env` fuera del workspace). Necesitas ambas capas: `shell=False` **más** allowlist + saneado de argumentos/rutas + entorno sin secretos."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Fuga de `os.environ` al proceso hijo** | `env` heredado expone `AWS_SECRET_ACCESS_KEY` si el agente corre `env` o `printenv` o lee `/proc/self/environ` | Pasar un diccionario `env` mínimo explícito sin secretos del host (`min_env`) |
| **Symlink dentro del workspace hacia `/etc/passwd`** | Una comprobación de string `".." not in arg` deja pasar `cat link_secreto` | Resolver `Path.resolve()` (sigue symlinks reales) y validar `resolved.is_relative_to(root)` |
| **Flood de salida infinita (`yes` / archivo de 500 MB)** | `subprocess.run(capture_output=True)` agota la RAM del servidor y bloquea el evento MCP | Limitar `timeout` estrictamente y truncar salida en `max_output_bytes` |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tu allowlist permite `cat`, `ls`, `head`. Llegan dos solicitudes:
- Request A: `"cat README.md && id"`
- Request B: `"cat ../../etc/passwd"`
- Request C: `"cat docs/notes.txt"`

1. Solo **Request C** debe ejecutarse (A contiene metacaracter `&&`; B escapa `workspace_root`).
2. Implementa el sandbox completo en `ps_055_sandbox_shell_tool/starter.py` y luego intégralo sobre el protocolo MCP stdio en `minilab_12_stdio_sandboxed_mcp`.
