# Cápsula OpenMAIC (20 min): Jerarquía de Excepciones, ContextVars y Pathlib Seguro

- **Curso:** CS-480 · **Módulo 0A (`week_00a_python_mastery`) · Sesión 4 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un agente en producción sobrevive a los fallos cuando clasifica errores para decidir reintentos (`TransientError` vs `PermanentError` vs `BudgetExceededError` + `ExceptionGroup` + `raise from`), propaga `trace_id` entre corrutinas con `contextvars.ContextVar` en logs JSON, y confina la E/S de disco contra Path Traversal y cortes a mitad de escritura.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00a_python_mastery/py_10_exception_hierarchy/starter.py` .. `py_12_file_io_and_pathlib/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En producción, un agente con herramientas de red y disco sufre 3 fallos clásicos:
  1) except Exception: retry()      ──► 💥 Reintenta 5 veces un 401 o BudgetExceededError (y borra causa con raise X)
  2) trace_id en variable global    ──► 💥 30 corrutinas mezclan su trace_id en logs tras cada await
  3) path = base / llm_filename     ──► 💥 Prompt injection "../../.env" lee secretos o write_text trunca state.json
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **3 escudos alrededor del agente**:
  1. **Triaje de Errores** (`Transient` -> retry | `Permanent` / `Budget` -> abort).
  2. **Etiqueta RFID `trace_id`** (`ContextVar` pegado a cada corrutina, no global).
  3. **Jaula de Disco** (`resolve().is_relative_to()` + escritura atómica `temp -> os.replace`).

### Guion de Voz (Profesor IA)
> "Cuando un agente sale a producción, todo falla: la red da timeouts, los usuarios compiten en el mismo Event Loop y el propio LLM puede intentar leer `../../.env` por una inyección en el prompt. Si reintentas errores permanentes, mezclas trazas de usuarios en los logs o dejas archivos JSON partidos por la mitad tras un crash, operar tu agente a las 3 AM se vuelve imposible."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Triaje, Pulsera RFID y Esclusa Atómica

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    E["Fallo / Petición"] --> T["Taxonomía: Transient vs Permanent vs Budget"]
    C["ContextVar trace_id"] -->|"Copia por Task asyncio"| L["JSON Log Estructurado"]
    P["Path(base, input)"] -->|"resolve().is_relative_to()"| W["write temp + os.replace"]
```

### Analogía Clave
- **Triaje hospitalario + Pulsera RFID + Bóveda con esclusa:**
  1. **Jerarquía de Excepciones (`TransientError`, `PermanentError`, `BudgetExceededError`):** En urgencias no reanimas igual un fallo temporal (timeout 503 -> reintento) que un error permanente (401/esquema roto -> fallar rápido) o límite de gasto (`BudgetExceededError` -> corte duro). `raise ... from e` conserva la historia clínica (`__cause__`) y `except*` filtra `ExceptionGroup` en tareas concurrentes.
  2. **`contextvars.ContextVar`:** Pulsera RFID que cada tarea `asyncio` lleva consigo cuando cede turno en un `await`. A diferencia de una variable global o `threading.local()`, las corrutinas del mismo hilo **no** se pisan el `trace_id`.
  3. **`pathlib.Path` seguro + escritura atómica:** El guardia resuelve la dirección física real (`resolve()`) para verificar que sigue dentro del edificio (`is_relative_to()`), y nunca sobrescribes el archivo final directo: escribes en un archivo temporal hermano y haces un cambio instantáneo (`os.replace`).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Encadenamiento + ExceptionGroup:
   try: ... except httpx.TimeoutException as e:
       raise TransientError("timeout LLM") from e   # Preserva __cause__!
   # Con TaskGroup: except* TransientError as eg: ... / except* BudgetExceededError: ...

2) ContextVar con token seguro:
   token = trace_id_var.set(req_id)
   try:
       await run_agent()      # Toda corrutina hija hereda req_id en JSONFormatter
   finally:
       trace_id_var.reset(token)

3) Sandbox + Escritura Atómica:
   safe_root = root.resolve()
   target = (safe_root / user_rel).resolve()
   if not target.is_relative_to(safe_root): raise PermissionError(...)
   # Crear temp en target.parent -> write + flush -> os.replace(tmp, target)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué tanta ceremonia con `resolve().is_relative_to()` si basta con chequear `if ".." in user_path: raise ValueError`? ¡Y para guardar JSON uso `target.write_text(data)` directo!"*
- **Respuesta del Profesor IA en Pizarra:**
  1. Escribe dos trampas que burlan `".." in user_path`: primero, `Path("/sandbox") / "/etc/passwd"` en Python **descarta `/sandbox`** y devuelve `/etc/passwd` sin contener `".."`! Segundo, un enlace simbólico (`symlink`) dentro del sandbox que apunte fuera tampoco tiene `".."`. Solo `.resolve()` en ambos extremos + `.is_relative_to()` detiene ambos vectores.
  2. Dibuja `target.write_text(data)` recibiendo un `SIGKILL` al 40%: `write_text` primero trunca el archivo a 0 bytes y escribe por bloques, dejando un JSON roto. Con `NamedTemporaryFile(dir=target.parent)` + `os.replace()`, los lectores ven o la versión anterior íntegra o la nueva íntegra.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Ruta absoluta o prefijo hermano en `pathlib`** | `user_path = "/etc/passwd"`, o `base = "/srv/app"` vs `target = "/srv/app_secrets/key"` | `Path(base) / "/etc/passwd"` ignora `base`; y `str(target).startswith(str(base))` acepta `/srv/app_secrets` como válido. `target.resolve().is_relative_to(base.resolve())` rechaza ambos. |
| **2. Olvidar `ContextVar.reset(token)` tras `.set()`** | `trace_id_var.set("req-42")` en un worker reutilizado sin `try ... finally: reset(token)` | La siguiente petición ejecutada en ese contexto hereda `"req-42"` en los logs JSON (*trace leak*). Siempre captura el `token` retornado por `.set()` y restáuralo en `finally`. |
| **3. Temporal en `/tmp` para `os.replace` hacia otro disco** | Crear archivo temporal en `/tmp` y llamar `os.replace(tmp, "/data/state.json")` | Si `/tmp` y `/data` viven en distintos sistemas de archivos/volúmenes, `os.replace` falla con `OSError: [Errno 18] Invalid cross-device link`. El temporal **debe** crearse en `target.parent`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Un usuario malicioso envía `filename = "/etc/hosts"` a tu herramienta de lectura confinada en `base = Path("/workspace/run_1")`, y en paralelo 2 corrutinas loggean con `trace_id_var`. ¿Cuál afirmación es correcta?

- **A)** `if ".." not in filename:` bloquea `/etc/hosts` de forma segura
- **B)** `(base / filename).resolve()` evalúa a `/etc/hosts`, y `is_relative_to(base.resolve())` devuelve `False` bloqueando el acceso; además, `ContextVar` aísla el `trace_id` por tarea `asyncio`
- **C)** `threading.local()` funciona igual que `ContextVar` entre dos tareas `asyncio` en el mismo Event Loop
- **D)** `target.write_text()` es atómico a nivel de sistema operativo si el texto mide menos de 64 KB

*(Respuesta correcta: **B**. Abre ahora `week_00a_python_mastery/py_10_exception_hierarchy/starter.py`, y continúa con `py_11_logging_and_observability/starter.py` y `py_12_file_io_and_pathlib/starter.py`).*
