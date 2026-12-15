# Cápsula 4 (20 min) — Errores Accionables para Auto-Corrección y Desk de Soporte (`MP5 Parte 1`)

- **Semana:** 7 · `week_07_tool_specs`
- **Laboratorios:** `ps_104_actionable_tool_error_messages`, `mp05_part1_support_desk_tools`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: Por qué `Invalid input` Provoca 5 Reintentos Iguales

```text
El LLM intenta crear un ticket con {"priority": "CRITICAL", "date": "14/12/2026"}.

❌ Error críptico en producción (bug clásico de ps_104):
   {"error": "400 Validation failed"}
   o peor: "Traceback (most recent call last): KeyError: 'CRITICAL' at line 214..."
   ──► El modelo NO sabe qué campo falló, qué formato sí se acepta ni cuáles enums son válidos!
   ──► Reintenta "CRITICAL", luego "HIGHEST", luego inventa... quema tokens y se rinde! 💥

✅ Error Accionable (Self-Healing Tool Error):
   {
     "retryable": true,
     "field": "priority",
     "error_code": "invalid_enum",
     "message": "Invalid priority 'CRITICAL'. Must be one of: low, medium, high, urgent.",
     "allowed_values": ["low", "medium", "high", "urgent"]
   }
   ──► En 1 solo turno el LLM se auto-corrige a "urgent" y completa la tarea! ✅
```

**Hoy aprendemos:** Convertir fallos opacos en **errores estructurados accionables (`ps_104`)** diseñados para humanos/LLMs sin filtrar stack traces internos, cerrando la **Semana 7** con el proyecto integrador **`mp05_part1_support_desk_tools`**.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Anatomía de un Error Auto-Correctivo

```mermaid
flowchart LR
    CALL["ToolCall con payload defectuoso"] --> GATE["Contrato + Validador"]
    GATE -->|"Fallo recuperable (formato/enum/missing)"| ERR["StructuredToolError (retryable=True + field + allowed + hint + example)"]
    GATE -->|"Fallo no recuperable (permiso denegado / recurso borrado)"| FATAL["StructuredToolError (retryable=False + no retry!)"]
    ERR -->|"Observación limpia"| LLM["LLM repara exactamente ese campo en el siguiente turno"]
```

**Analogía de Sistemas:** Un buen compilador moderno (como Rust `rustc` o Python 3.12) no dice `"SyntaxError: bad file"`: señala **la línea/campo exacto (`priority`)**, explica **qué esperaba (`ISO-8601 YYYY-MM-DD` o `allowed_values`)** y sugiere **cómo corregirlo** en el acto — sin volcar direcciones de memoria ni credenciales internas del servidor.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Diseño de Mensajes y Debate con Mateo

### Visual en Pizarra (`ps_104` — Bug vs. Reparación)
```text
❌ ANTES (Bug silencioso en ps_104/starter.py):
   except Exception as exc:
       return f"Internal error in /srv/app/db_pool.py line 88: {type(exc).__name__}"
   Problemas:
     1) Expone rutas internas del servidor (/srv/app/...).
     2) Omite qué parámetro falló y qué valores válidos acepta el esquema.
     3) Marca errores de permisos (`Unauthorized`) igual que errores tipográficos (`retryable` confuso).

✅ DESPUÉS (Contrato Accionable):
   - Distinguir: `retryable=True` (validation/format/not_found_hint) vs `retryable=False` (forbidden/quota)
   - Sanitizar rutas/stacktraces y secretos (`POSTGRES_DSN`, tokens)
   - Incluir `field`, `error_code`, `expected_format` / `allowed_values` y `suggestion` concreta!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si le devolvemos `retryable=True` + `allowed_values` + ejemplo válido en cada error de herramienta, ¿un agente torpe no podría abusar reintentando `Unauthorized` 10 veces? ¿Y no basta simplemente pasarle `str(e)` de Python sin armar un dataclass de error?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Nunca marcar errores no recuperables como `retryable=True`:** Si el rol del usuario no tiene permiso (`permission_denied`) o un servicio está caído (`upstream_unavailable` tras backoff), decirle `retryable=False` y *"do not retry with another user_id; inform the user"* detiene al agente en seco en lugar de quemar 5 reintentos absurdos.
  2. **Por qué `str(exc)` puro falla para auto-corrección:** `ValueError("invalid literal for int() with base 10: 'urgent'")` no le dice al LLM *qué parámetro* tenía `'urgent'`, ni si el rango válido es `1..4` o `1..10`. El error accionable acorta el loop agéntico a **1 sola reparación**.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Fuga de secretos o stack traces internos en el error (`ps_104`)** | Excepción de DB incluye `"postgresql://admin:pass123@db/prod"` o rutas `/home/...` | **Redactar/enmascarar credenciales y filepaths** antes de devolver el mensaje al modelo; jamás filtrar stack traces crudos en contexto de usuario/LLM. |
| **2. Marcar fallos de permiso/política como `retryable=True` (`ps_104`)** | Rol `"agent_l1"` intenta `approve_large_refund(amount=50000)` | Devolver `error_code="permission_denied"`, **`retryable=False`**, indicando el límite máximo del rol (`<= 500`) o necesidad de escalamiento humano. |
| **3. Lista enorme de valores válidos (`10,000` IDs) en `allowed_values` (`mp05_part1`)** | Error de cliente desconocido pretende volcar `10,000` `customer_id` dentro del mensaje | Acotar sugerencias al formato esperado (ej. regex `CUST-\\d{4}`) o `top-3` candidatos más cercanos (`did_you_mean`), protegiendo la ventana de contexto. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Al ejecutar un despacho en tu **Support Desk (`mp05_part1`)**, recibes dos fallos seguidos:
1. `lookup_ticket(ticket_id="123")` falla porque el formato requerido es `TKT-XXXXXX` (ej. `"TKT-004120"`).
2. `close_ticket(ticket_id="TKT-004120")` falla porque el usuario autenticado tiene rol `"readonly"`.

¿Qué pareja de respuestas de error accionables (`ps_104`) debe devolver tu framework?

- **A)** Ambos con `"Error: 400"` y `retryable=True` para que el LLM lo intente de nuevo
- **B)** Stack trace completo de Python con los números de línea de `handlers.py`
- **C)** El fallo 1 devuelve **`retryable=True`**, `field="ticket_id"`, formato esperado `TKT-XXXXXX` y ejemplo; el fallo 2 devuelve **`retryable=False`**, `error_code="permission_denied"`, explicando que el rol `"readonly"` no puede cerrar tickets
- **D)** El fallo 2 devuelve automáticamente el listado de todos los usuarios `"admin"` del sistema para que el LLM suplante uno

*(Respuesta correcta: **C**. Abre ahora `week_07_tool_specs/ps_104_actionable_tool_error_messages/starter.py` y luego integra el escritorio completo en `week_07_tool_specs/mp05_part1_support_desk_tools/starter.py`).*
