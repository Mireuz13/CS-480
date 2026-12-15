# Sesión 01 — Colas de Trabajo para Agentes y Health Checks con Warm-Up

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_095_agent_work_queue_workers`, `ps_096_fix_warmup_health_check_kill`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Despliegas 6 pods de workers para agentes locales/modelos vLLM:
1. Cada worker necesita **45 segundos** cargando índices BM25/pesos antes de servir su primer turno, pero Kubernetes empieza a disparar `livenessProbe` a los 5 segundos (`period=5s, failureThreshold=3`). A los 20 segundos, Kubernetes **mata y reinicia los pods en bucle infinito (*CrashLoopBackOff*) justo cuando estaban terminando de arrancar** (`ps_096`).
2. Mientras tanto, la cola de trabajo síncrona procesa tareas de 1 en 1 sin visibilidad de ACK/retry/DLQ (`Dead-Letter Queue`), perdiendo trabajos cuando un worker falla a mitad de camino (`ps_095`).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Work Queue + Startup/Readiness/Liveness Probes

```mermaid
flowchart LR
    Q[("Work Queue\n(ack / visibility timeout / DLQ)")] --> W["Worker Pool (ps_095)"]
    W -->|"StartupProbe / Warmup phase\nNO matar por liveness!"| S1["1. LOADING (warmup=True)"]
    S1 -->|"weights & cache listos"| S2["2. READY (readiness=200, liveness=200)"]
    S2 -->|"fallo crítico real post-warmup"| S3["3. UNHEALTHY -> restart"]
    W -->|"nack tras max_attempts"| DLQ[("Dead-Letter Queue")]
```

**Distinción sagrada en Kubernetes / Sistemas Distribuidos:**
- **Startup Probe / Warmup Grace Period:** protege al worker mientras inicializa modelos/índices. Mientras está en *warm-up*, **Liveness NUNCA debe matar al proceso** y **Readiness debe devolver `503`** para que el balanceador no envíe tráfico prematuro!
- **Readiness Probe:** controla si recibe tráfico/jobs nuevos (`True` solo si ya cargó dependencias y no está en shutdown).
- **Liveness Probe:** controla si el proceso se quedó realmente bloqueado (`deadlock`/corrupción) **después** de terminar el arranque.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Work Queue con Ack/Lease & DLQ (`ps_095`):**
   - `enqueue(task)`: encola con `attempts=0`.
   - Worker hace `lease_next(now)`: marca tarea `in_flight` temporalmente (visibility timeout).
   - Si concluye bien -> `ack(task_id)`. Si lanza error -> `retry_or_dlq(task_id)`: reencola con incremento de intento hasta `max_attempts`, luego mueve a `dead_letter_queue`.
   - Si un worker muere en silencio y expira `visibility_timeout`, la cola recupera automáticamente la tarea (*reclaim_expired*).
2. **Health Check consciente de Warm-up (`ps_096`):**
   - Estados explícitos: `"starting"`, `"ready"`, `"unhealthy"`, `"draining"`.
   - `evaluate_probes(state, now)`:
     - `ready == True` solo en estado `"ready"` y heartbeat vigente.
     - `alive == True` mientras `state == "starting"` y `elapsed_since_start <= startup_grace_seconds`! Solo mata si excede `startup_grace_seconds` sin completar arranque, o si tras ser `"ready"` falla `>= failure_threshold` heartbeats consecutivos.

> **Estudiante IA Escéptico:** *"¿Por qué no simplemente subir el intervalo del `livenessProbe` a 60 segundos para evitar que mate el arranque en vez de separar `startupProbe` / `readiness`?"*
> **Profesor Senior:** *"Porque si pones `liveness` cada 60 segundos con `failureThreshold=3`, un worker que realmente entró en deadlock en producción tarda **3 minutos enteros** en ser detectado y reiniciado! Separar **Startup/Warm-up** (largo) de **Liveness** (rápido tras arrancar) y **Readiness** (quita tráfico al instante) te da arranque seguro y recuperación veloz."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Liveness evalúa igual durante warm-up (`ps_096`)** | Worker muere exactamente a los 15s en bucle infinito (*CrashLoopBackOff*) | Eximir liveness hasta superar `startup_grace_seconds` (o usar estado `"starting"` + readiness=False) |
| **Readiness responde `200 OK` antes de terminar el warm-up** | Balanceador manda requests que chocan contra modelo `None` devolviendo HTTP 500 | Readiness estrictamente `False` hasta finalizar carga de modelo/conexiones |
| **Cola borra el mensaje al sacarlo (`pop` sin ACK)** | Si el proceso muere por OOM en medio del turno, la tarea desaparece para siempre | Lease con `visibility_timeout` + `reclaim_expired` + `ack` explícito al terminar |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tu worker necesita `30s` para cargar embeddings en memoria. En `t = 12s`:
1. ¿Qué debe devolver el **Readiness Probe**? **`False / 503`** (aún no recibe tráfico).
2. ¿Qué debe devolver el **Liveness Probe**? **`True / 200`** (aún dentro del `startup_grace_seconds = 30s`; NO reiniciar!).
3. Implementa la cola resiliente en `ps_095_agent_work_queue_workers` y corrige el health check asesino en `ps_096_fix_warmup_health_check_kill`.
