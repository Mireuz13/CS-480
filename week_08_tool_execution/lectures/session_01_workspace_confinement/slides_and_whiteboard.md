# Cápsula 1 (20 min) — Fronteras de Seguridad en Archivos y Prevención de Path Traversal

- **Semana:** 8 · `week_08_tool_execution`
- **Laboratorio:** `ps_054_confine_file_tools_to_workspace`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: El `read_file` que Leyó `/etc/shadow`

```text
El desarrollador valida "seguridad de archivo" así:

❌ Código vulnerable en producción:
   def read_workspace_file(workspace: Path, user_path: str) -> str:
       target = workspace / user_path
       if not str(target).startswith(str(workspace)):   # 💥 ¡DOBLE TRAMPA MORTAL!
           raise PermissionError("Out of workspace")
       return target.read_text()

Trampa 1: user_path = "../../etc/passwd"
   str(workspace / "../../etc/passwd") = "/srv/repo/../../etc/passwd"
   Empieza literalmente con "/srv/repo"! ──► Pasa `.startswith()` SIN RESOLVER `..`! 💥
Trampa 2: enlace simbólico (symlink) `logs/leak -> /etc/passwd`
   Incluso con Path.normpath, `os.path.abspath` NO resuelve symlinks -> fuga de sistema! 💥
```

**Hoy aprendemos:** Blindar herramientas de sistema de archivos (`ps_054`) usando **`Path.resolve()`** y **`Path.is_relative_to()`**, deteniendo *path traversal*, escapes por enlaces simbólicos y colisiones de prefijo parcial (`/srv/repo_secret`).

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Resolución Canónica y Jaula Real

```mermaid
flowchart LR
    RAW["user_path recibido del LLM"] --> CHK{"¿Vacío, null byte o ruta absoluta externa?"}
    CHK -- "Sí" --> DENY["Rechazar de inmediato (PermissionError / ValueError)"]
    CHK -- "No" --> RES["resolved_target = (root / user_path).resolve()"]
    RES --> REL{"resolved_target.is_relative_to(root.resolve())?"}
    REL -- "False (incluye symlinks!)" --> BLOCK["Bloquear fuga fuera del sandbox!"]
    REL -- "True" --> SAFE["Operación segura (read/write/list) dentro de jaula"]
```

**Analogía de Sistemas:** No revises la dirección escrita en el sobre antes de caminar (`"/mi_casa/../../banco"`); sigue todas las puertas y pasadizos secretos (**symlinks + `resolve()`**) hasta llegar al edificio físico real y verifica entonces con coordenadas GPS (`is_relative_to`) si sigues dentro de tu terreno.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Trampa del Prefijo Parcial y Debate con Sofía

### Visual en Pizarra
```text
Comparativa de Checks con `root = Path("/tmp/ws").resolve()`:

  1) Intento Sibling Prefix Attack: `target = Path("/tmp/ws_secrets/key.pem")`
     ❌ string check: `str(target).startswith("/tmp/ws")` ──► True!! 💥 ¡FUGA!
     ✅ Path.is_relative_to: `Path("/tmp/ws_secrets/key.pem").is_relative_to(Path("/tmp/ws"))` ──► False ✅

  2) Intento Traversal + Symlink: `root/link` -> `/etc/hosts`
     ❌ `os.path.normpath` sin `resolve()`: cree que `/tmp/ws/link` está adentro! 💥
     ✅ `target.resolve()` sigue el symlink a `/etc/hosts` -> `is_relative_to(root_real)` ──► False ✅

  3) Escritura en archivo nuevo cuyos padres aún no existen (`logs/2026/app.log`):
     Python `Path.resolve(strict=False)` resuelve ancestros existentes y normaliza el resto!
     (Pero atención: si el padre es un symlink malicioso hacia `/etc/`, `resolve()` lo atrapa igual!).
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si primero rechazo cualquier path que contenga `'..'` o empiece con `'/'` usando regex antes de abrir el archivo, ¿para qué complicarme llamando a `resolve()` e `is_relative_to()`?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Dos razones mortales por las que filtrar `'..'` por texto nunca basta:**
     - Primero, **enlaces simbólicos (*symlinks*)**: una ruta aparentemente inocente como `"uploads/avatar.txt"` sin ningún `..` ni `/` inicial puede ser un symlink en el workspace apuntando a `/etc/passwd` o `~/.ssh/id_rsa`.
     - Segundo, **falsos positivos válidos o codificaciones**: una ruta legítima como `"src/a/../b.py"` cae dentro del workspace pero un simple `".."` substring la rechaza, mientras rutas como `"subdir/.."` o nombres con doble punto `"v1..2.txt"` confunden regex ingenuas. `resolve()` + `is_relative_to()` es **la verdad única del kernel sobre inodos/rutas reales**.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Ataque por directorio hermano con mismo prefijo** | `workspace = "/tmp/ws"` vs `target = "/tmp/ws_admin/secret.txt"` | Nunca usar `str(target).startswith(str(workspace))`; usar **`resolved_target.is_relative_to(resolved_root)`** (o verificar componente de ruta completo). |
| **2. Escape por enlace simbólico dentro del workspace** | `workspace/doc.txt -> /etc/passwd` (sin `..` ni ruta absoluta en el input) | `resolve()` **sigue el symlink hasta el destino real** y bloquea antes de abrir/leer/escribir. |
| **3. Bytes nulos (`\x00`), ruta vacía o sobreescritura accidental del propio root** | `user_path = "a.txt\x00.png"` o `write_file(".", "boom")` | Rechazar `\x00` y rutas vacías; impedir operaciones destructivas de escritura/borrado cuando `resolved_target == resolved_root`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu agente intenta llamar a `workspace_read_file(workspace=Path("/app/work"), rel_path=p)` en tres casos:
1. `p = "notes/../notes/todo.md"` (archivo real dentro de `/app/work/notes/todo.md`)
2. `p = "../work_secret/keys.env"` (directorio hermano `/app/work_secret/keys.env`)
3. `p = "link_to_etc"` (symlink dentro de `/app/work` apuntando a `/etc/hosts`)

Con confinamiento seguro usando `.resolve()` e `.is_relative_to(workspace.resolve())`:

- **A)** Casos 1 y 2 son permitidos porque `"../work_secret"` empieza con `"/app/work"`, y Caso 3 es permitido porque `"link_to_etc"` no tiene `".."`
- **B)** Caso 1 se permite (resuelve dentro de `/app/work/notes/todo.md`), mientras **Caso 2 y Caso 3 son bloqueados** porque sus rutas resueltas reales quedan fuera de `/app/work`
- **C)** Solo Caso 3 se permite y Casos 1 y 2 se bloquean por contener `".."`
- **D)** Todos los casos se permiten si el usuario ya inició sesión

*(Respuesta correcta: **B**. Abre ahora `week_08_tool_execution/ps_054_confine_file_tools_to_workspace/starter.py`).*
