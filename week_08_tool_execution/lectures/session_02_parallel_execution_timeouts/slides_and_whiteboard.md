# Cápsula 2 (20 min) — Ejecución Paralela de Herramientas con Timeouts Aislados

- **Semana:** 8 · `week_08_tool_execution`
- **Laboratorio:** `ps_048_parallel_tools_with_timeouts`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: El `asyncio.gather` que Botó el Turno Entero

```text
El LLM solicita 4 herramientas de lectura en un turno:
  1) fetch_profile      (tarda 40 ms -> OK)
  2) fetch_orders       (tarda 55 ms -> OK)
  3) fetch_legacy_erp   (se cuelga 45 segundos!)
  4) fetch_audit_log    (lanza TimeoutError o ValueError!)

❌ Patrón ingenuo A (Ejecución secuencial):
   40 + 55 + 45000 + ... ──► Turno bloqueado! 💥
❌ Patrón ingenuo B (`asyncio.gather(*tasks)` sin `return_exceptions` ni `wait_for` individual):
   Cuando `fetch_audit_log` falla a los 20ms, `gather` ABORTA y pierde TODOS los resultados de profile y orders! 💥
   O peor: si aplicas un timeout global único y una tarea tarda más, cancelas datos válidos o dejas colgada la corutina sin cancelar!
```

**Hoy aprendemos:** Ejecutar lotes de herramientas en paralelo (`ps_048`) manteniendo el **orden original de emisión de resultados**, aplicando **`asyncio.wait_for` individual por tool call** (aislando errores y timeouts por `call_id`), y acotando la concurrencia con un **semáforo**.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Aislamiento por Corutina, Semáforo y Orden Estable

```mermaid
flowchart TB
    L["Lote [Call0, Call1, Call2, Call3]"] --> SEM["asyncio.Semaphore(max_concurrency)"]
    SEM --> T0["Task 0 + wait_for(timeout_0) -> Result 0 (index 0)"]
    SEM --> T1["Task 1 + wait_for(timeout_1) -> Result 1 (index 1)"]
    SEM --> T2["Task 2 + wait_for(timeout_2) -> TIMEOUT aislado!"]
    SEM --> T3["Task 3 + wait_for(timeout_3) -> ERROR capturado!"]
    T0 & T1 & T2 & T3 --> MERGE["Recolección determinista ordenada por índice / call_id (1 mensaje por cada ToolCall!)"]
```

**Analogía de Sistemas:** Si envías a 4 repartidores en moto con cronómetro propio (**`wait_for` individual**) y uno pincha llanta en el kilómetro 2, **no tiras a la basura** los 3 paquetes que ya llegaron a la oficina. Además limitas las motos saliendo a la vez (**`Semaphore`**) para no saturar tu propio pool de base de datos, y acomodas cada entrega en su **mismo casillero numerado (`call_id`)** para que la API del LLM no rechace tu historial.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica `asyncio` y Debate con Mateo

### Visual en Pizarra
```text
Invariantes de `run_parallel_tools(calls, executor, timeout_s=..., max_concurrency=...)`:

1) Regla de Oro del Protocolo Tool-Calling:
   N calls entrantes  ===  exactamente N ToolResults salientes en mismo orden / por call_id!
   (Nunca omitir una call que hizo timeout -> causaría `400 Missing tool response for call_id`!)

2) Error silencioso con `Semaphore` dentro de `wait_for` vs afuera:
   - Si adquieres el semáforo DENTRO de `wait_for(timeout)`: espera en cola consume tu presupuesto de timeout! ✅ (o según contrato, evita bloquear eternamente esperando slot!)
   - En Python 3.11+ `asyncio.wait_for` cancela la tarea interna ante TimeoutError y espera su cancelación.

3) Speedup cuantitativo real (4 tasks de 0.15s c/u, max_concurrency=4):
   - Secuencial : 4 * 0.15s = ~0.60s 💥
   - Paralelo   : ~max(0.15s) = ~0.16s ✅ (4x más rápido!)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, ¿no sería más limpio usar `asyncio.as_completed()` e ir entregando los resultados en el orden en que terminan primero para ahorrar microsegundos, en lugar de esperar y reordenar al final? Y si `max_concurrency` no se limita, ¿qué problema hay con lanzar 500 corutinas a la vez?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué mantener el orden (o mapeo exacto por `call_id`):** Varios SDKs y evaluadores verifican posición 1-a-1 frente a `assistant.tool_calls`, y el comportamiento determinista en tests no debe depender de cuál thread/socket terminó 2 ms antes por jitter del OS. En todo caso debes esperar todas (o su timeout individual) antes de invocar al modelo en el siguiente turno, porque una sola petición sin su `tool_call_id` provoca un rechazo `400 Bad Request` en la API del proveedor!
  2. **Por qué el semáforo (`max_concurrency`) es vital:** Si el modelo genera un lote de 80 búsquedas simultáneas contra tu API interna o base SQLite/Postgres, lanzarlas todas sin semáforo dispara `429 Too Many Requests` o agota descriptores/conexiones. El semáforo mantiene alto paralelismo sin auto-DoS.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Captura parcial vs. caída total de `gather`** | Call A responde OK (10ms); Call B lanza `RuntimeError` (15ms) | Aislamiento por llamada (`status="error"`, `retryable=...`): **Call A conserva su salida exitosa**; nunca dejar que una excepción en B aborte todo el lote. |
| **2. Timeout de una sola llamada lenta** | Call C duerme `2.0s` cuando `timeout_s = 0.05s` | `asyncio.wait_for` cancela Call C en `~0.05s`, emite `ToolExecutionResult(status="timeout", call_id=C.id)` sin bloquear a A ni perder B. |
| **3. Fuga silenciosa de excepción de cancelación o pérdida de orden** | Tareas tardan `[0.06s, 0.01s, 0.03s]` | La lista devuelta DEBE preservar exactamente `[call_0, call_1, call_2]` aunque `call_1` haya terminado primero! Capturar `asyncio.CancelledError` solo si fue disparado por timeout interno sin tragar cancelaciones externas del caller. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Ejecutas en paralelo (`timeout_s = 0.10`, `max_concurrency = 2`) tres herramientas enviadas por el LLM en este orden:
- `c0`: tarda `0.05s`, retorna `{"temp": 22}`
- `c1`: duerme `1.00s` (lenta!)
- `c2`: tarda `0.01s`, retorna `{"ok": true}`

¿Cuál debe ser el resultado exacto de `run_parallel_tools`?

- **A)** Retorna solo `[c2, c0]` ordenados por llegada rápida y omite `c1`
- **B)** Lanza `TimeoutError` global deteniendo `c0` y `c2` sin resultado alguno
- **C)** Termina en **`~0.10s–0.15s`** devolviendo una lista de **3 elementos en orden `[c0 (ok), c1 (status='timeout'), c2 (ok)]`**, conservando íntegros los resultados de `c0` y `c2` y manteniendo 1 resultado por cada `call_id`
- **D)** Ejecuta secuencialmente `c0 -> c1 -> c2` sumando `1.06s` antes de fallar

*(Respuesta correcta: **C**. Abre ahora `week_08_tool_execution/ps_048_parallel_tools_with_timeouts/starter.py`).*
