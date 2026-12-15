# Cápsula 3 (20 min) — Idempotencia en Efectos Secundarios y Deduplicación de Llamadas

- **Semana:** 8 · `week_08_tool_execution`
- **Laboratorios:** `ps_105_idempotent_tool_execution`, `ps_107_deduplicate_repeated_tool_calls`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: El Reembolso Doble y el Bucle que Repite Lecturas

```text
Escenario A — Doble Cobro / Doble Reembolso (ps_105, modo debug):
  El LLM llama a `refund_charge(charge_id="CHG-1", amount_cents=5000, idempotency_key="req-99")`.
  El cliente sufre un timeout de red justo cuando el servidor ya aplicó el reembolso -> el agente REINTENTA!
  ❌ En el servidor actual (starter.py): busca mal la clave (o no guarda resultado previo / falla por mutex),
     y aplica OTRO reembolso de $50! ──► ¡$100 perdidos por 1 solo reclamo! 💥

Escenario B — Caché ingenuo de Llamadas Repetidas (ps_107):
  Turno 1: read_file("app.py") -> devuelve "v1" (almacenado en cache de llamadas).
  Turno 2: write_file("app.py", "v2") -> ¡MODIFICA "app.py"!
  Turno 3: read_file("app.py") -> ❌ Cache ingenuo devuelve "v1" obsoleto en vez de invalidar la caché tras mutación! 💥
```

**Hoy aprendemos:** Proteger efectos secundarios con **almacenamiento de idempotencia seguro ante conflictos de payload (`ps_105`)**, y deduplicar lecturas repetidas en el agente con **clave canónica JSON + invalidación tras mutaciones (`ps_107`)**.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Clave de Idempotencia vs. Caché Invalidado por Mutación

```mermaid
flowchart LR
    subgraph IDEM["Idempotencia en Mutaciones (ps_105)"]
        K["(tool_name, idempotency_key, args_hash)"] --> CHK{"¿Ya existe key?"}
        CHK -- "No" --> RUN["Ejecuta 1 sola vez + persiste (args_hash, result)"]
        CHK -- "Sí + MISMO args_hash" --> REP["Replay cacheado (0 efecto secundario extra!)"]
        CHK -- "Sí + DISTINTO args_hash" --> CONF["Rechazar con IdempotencyConflictError! 💥"]
    end
    subgraph DEDUP["Deduplicación de Lecturas (ps_107)"]
        R["read/search call"] --> C{"¿En cache y epoch vigente?"}
        M["write/delete/mutate call"] --> INV["Incrementa epoch / invalida cache afectado!"]
    end
```

**Analogía de Sistemas:**
- **Idempotencia (`ps_105`)** es el **nº de cheque único** en un banco (estilo Stripe `Idempotency-Key`): si mandas el mismo cheque dos veces por mala señal de red, se cobra una sola vez y te devuelven el mismo recibo; si mandas el **mismo número de cheque con otro monto (`args_hash` distinto)**, el cajero lo rechaza por fraude/conflicto!
- **Deduplicación (`ps_107`)** es la **caché L1 con coherencia tras escrituras**: leer el mismo archivo sin haber tocado el disco ahorra I/O; pero apenas un `write_file` o `refund` modifica el estado, la caché antigua queda **invalidada**.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Trampas Clásicas y Debate con Sofía

### Visual Comparativo en Pizarra
```text
1) Bug silencioso de Idempotencia (ps_105 — qué falla en starter.py):
   a) Calcula hash del dict con `str(args)`: {"a": 1, "b": 2} vs {"b": 2, "a": 1} dan hashes DISTINTOS!
      ✅ Usar `json.dumps(args, sort_keys=True, separators=(",", ":"))` canónico!
   b) Reusa la misma `idempotency_key` con `amount_cents=9999` en lugar de `5000` -> ¡Silenciosamente devuelve recibo viejo de $50!
      ✅ Verificar `stored.args_digest == current_digest` o lanzar `IdempotencyConflictError`!
   c) Al fallar una validación/excepción temprana antes de ejecutar, guarda o bloquea para siempre la key!

2) Bug de Deduplicación en Agente (ps_107):
   - No guarda orden en JSON (`read(x=1, y=2)` vs `read(y=2, x=1)`).
   - Solo deduplica lecturas idénticas consecutivas, O peor: sigue sirviendo cache de lectura DESPUÉS de una mutación (`write`, `delete`, `post`)!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, si `ps_105` detecta que una clave de idempotencia ya se ejecutó, ¿no debería siempre devolver el resultado guardado sin mirar qué traen los argumentos nuevos? ¡Total ya se cobró una vez! Y en `ps_107`, ¿por qué invalidar la caché de lectura tras un `write_file` en un solo archivo si los demás archivos no cambiaron?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué comparar `args_digest` en idempotencia es obligatorio (*Payload Mismatch Trap*):** Si un bug en el agente o un reintento accidental reenvía `idempotency_key="k1"` pero con `amount_cents=9000` (cuando `k1` creó originalmente `amount_cents=500`), devolver silenciosamente `OK: 500` le hace creer al flujo de negocio que se procesaron `$90`. El estándar Stripe y de producción exige **rechazar explícitamente (`409 / IdempotencyConflictError`)** cualquier reutilización de clave con parámetros distintos.
  2. **Invalidación conservadora vs. granular (`ps_107`):** Cuando conoces el recurso afectado (ej. `path`), invalidar esa clave o el prefijo es genial; si la mutación tiene alcance global o desconocido (`bash_exec`, `run_tests`), **invalidar todo el snapshot de lecturas (subir `epoch`)** evita al 100% que el modelo alucine sobre un estado de archivo viejo tras compilar o editar código!

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Orden de claves JSON rompiendo igualdad lógica (`ps_105` / `ps_107`)** | Llamada 1: `{"a": 1, "b": 2}`; Llamada 2: `{"b": 2, "a": 1}` | Canonicalizar siempre con `json.dumps(..., sort_keys=True)` para generar la firma de argumentos; jamás depender del orden de inserción ni de `str(dict)`. |
| **2. Reintentos tras fallo transitorio antes del commit (`ps_105`)** | En intento 1 falló un pre-check sin mutar estado, o dos threads llegan a la vez con la misma key | Proteger la sección crítica con `Lock` por tienda de idempotencia (en ejecución concurrente real), y no persistir fallos transitorios no ejecutados salvo política explícita de registro fallido. |
| **3. Cachear por error herramientas mutadoras como si fueran lecturas (`ps_107`)** | El modelo llama dos veces a `create_charge(...)` o `append_line(...)` sin idempotency key en deduplicador de solo-lectura | Marcar cada tool como `cacheable: bool` (solo lecturas puras `read_only=True` son auto-deduplicables en `ps_107`; cualquier tool marcada `mutating=True` invalida caché y **nunca** se salta silenciosamente salvo contrato explícito de idempotencia o bloqueo por bucle!). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Auditas esta secuencia ejecutada en un turno de tu agente combinando `ps_105` y `ps_107`:
1. `read_file(path="config.json")` -> devuelve `'{"retries": 2}'` (llamada real #1)
2. `read_file(path="config.json")` -> ¿cache hit o llamada real?
3. `write_file(path="config.json", content='{"retries": 5}')` -> escribe `'{"retries": 5}'`
4. `read_file(path="config.json")` -> ¿qué debe devolver?

Simultáneamente, sobre el handler idempotente `refund_charge`:
- Invocas `key="idem-42"` con `{"charge_id": "C1", "amount": 500}` -> ejecuta (`balance` baja `-500`).
- Reintentas `key="idem-42"` con `{"amount": 500, "charge_id": "C1"}`.
- Luego un bug envía `key="idem-42"` con `{"charge_id": "C1", "amount": 900}`.

- **A)** Paso 2 hace lectura real; Paso 4 devuelve `'{"retries": 2}'`; `idem-42` con `900` devuelve éxito de `500`
- **B)** Paso 2 usa **cache hit** (no llama al disco); Paso 3 (`write_file`) **invalida la caché de lectura**, por lo que Paso 4 lee `'{"retries": 5}'` actualizado; en idempotencia, el reintento con `{"amount": 500, "charge_id": "C1"}` hace **replay sin cobrar de nuevo**, y el reintento con `amount=900` lanza **`IdempotencyConflictError`**
- **C)** El orden distinto de claves JSON entre `"charge_id"` y `"amount"` ejecuta el reembolso dos veces
- **D)** Ninguna herramienta de escritura debe invalidar la caché de lecturas

*(Respuesta correcta: **B**. Abre ahora `week_08_tool_execution/ps_105_idempotent_tool_execution/starter.py` y `week_08_tool_execution/ps_107_deduplicate_repeated_tool_calls/starter.py`).*
