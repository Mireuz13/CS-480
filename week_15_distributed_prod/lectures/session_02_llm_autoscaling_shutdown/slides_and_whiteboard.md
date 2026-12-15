# Sesión 02 — Autoscaling por Cola/Concurrencia (No CPU) y Graceful Shutdown

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_097_fix_cpu_based_llm_autoscaler`, `ps_098_fix_graceful_shutdown_task_drop`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Dos Bugs clásicos de infraestructura agéntica en nube:
1. **Autoscaler ciego mirando CPU (`ps_097`):** tienes 400 mensajes acumulados esperando respuesta de APIs OpenAI/Anthropic. Cada worker usa `await httpx.post(...)`, así que **la CPU marca `8%` (idle I/O wait)**! El autoscaler decide **reducir réplicas de 8 a 2**, multiplicando la latencia p99 de `3s` a `180s`.
2. **Shutdown asesino (`ps_098`):** llega `SIGTERM` durante un deploy; el worker responde cancelando o rompiendo el bucle al instante mientras 4 tareas tardaban `200ms` más en terminar, dejando pagos y estados de agente a medio escribir (*in-flight task drops*).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Queue-Depth Autoscaling + Drain-on-SIGTERM

```mermaid
flowchart LR
    M["Métricas reales I/O-bound:\nqueue_depth + in_flight / capacity"] --> AS["Autoscaler (ps_097)\nScale Up si queue_depth > target\n+ cooldown antioscilación"]
    SIG["SIGTERM / Shutdown"] --> DRAIN["1. Readiness = False (dejar de tomar nuevas tareas)"]
    DRAIN --> WAIT["2. Esperar tareas in-flight hasta drain_timeout"]
    WAIT --> REQUEUE["3. Solo tras timeout: nack/requeue pendientes (cero drops!)"]
```

En cargas **I/O-bound (APIs LLM + tool calls en red)**:
- **La saturación NO se ve en `%CPU`.** Se ve en **profundidad de cola (`queue_depth`)**, **slots de concurrencia ocupados (`in_flight / max_concurrency`)** y **latencia en cola (*queue wait time*)**.
- Y al desplegar nuevas versiones (**Graceful Shutdown**, `ps_098`): primero cerrar admisión (`stop_accepting`), luego drenar tareas activas hasta `drain_timeout`, y si alguna excede el límite, devolverla limpiamente a la cola antes de cerrar conexiones.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Autoscaler basado en presión real (`ps_097`):**
   - Fórmula de capacidad deseada: `needed_by_work = ceil((queue_depth + in_flight) / target_jobs_per_replica)`.
   - Acotar en `[min_replicas, max_replicas]`.
   - Aplicar histéresis / *stabilization cooldown* al reducir (*scale down*) para no oscilar (*thrashing*) cada 5 segundos.
   - Si el cluster corre inferencia GPU o I/O externo, tomar el máximo requerimiento entre métricas válidas (`queue_depth`, `inflight_ratio`, nunca bloquear scale-up porque `cpu < 20%`!).
2. **Apagado Limpio (`ps_098`):**
   - Bandera `shutting_down = True` deja de extraer ítems nuevos de la cola de inmediato.
   - Esperar mediante `asyncio.gather` / `wait(..., timeout=drain_timeout)` a que concluyan las tareas ya arrancadas en vuelo.
   - Confirmar (`ack`) las finalizadas a tiempo; cualquier tarea aún abierta pasado `drain_timeout` debe llamar `requeue`/`nack` explícito antes de cancelar y cerrar el proceso!

> **Estudiante IA Escéptico:** *"En autoscaling, si la GPU está al 95% aunque la cola de HTTP parezca vacía todavía, o la cola tiene 200 tareas con CPU al 5%, ¿cuál métrica manda?"*
> **Profesor Senior:** *"Exacto — en arquitecturas mixtas (APIs LLM I/O + modelos locales GPU/KV-cache), **nunca escales hacia abajo ni frenes scale-up por culpa de CPU baja** mientras exista presión en cola o slots/GPU. Combinar métricas tomando el máximo de réplicas requeridas por carga pendiente y saturación protege todos los cuellos de botella."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Gating de CPU sobre tráfico async I/O (`ps_097`)** | `cpu_util == 5%` dispara scale-down en pleno pico de 1,000 requests LLM | Ignorar CPU baja como freno; escalar por `(queue_depth + in_flight) / target_concurrency` |
| **Flapping / Scale-down inmediato tras 1 segundo vacío** | Sube a 10 nodos, baja a 2 al segundo siguiente y quema cold-starts de warm-up | Ventana de enfriamiento (*cooldown*) antes de reducir réplicas |
| **Loop cancela worker antes de reencolar en shutdown (`ps_098`)** | Tareas en curso al recibir `SIGTERM` se pierden en un limbo hasta que expire un timeout largo (o se pierden por completo) | `stop_accepting` -> drenar con `drain_timeout` -> `nack/requeue` explícito en timeout/`CancelledError` |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes `current_replicas = 2`, `cpu_percent = 6.0`, `queue_depth = 50`, `in_flight = 8`, `target_concurrency_per_worker = 10` (`max_replicas = 12`).
1. ¿Cuántas réplicas requiere el autoscaler? `ceil((50 + 8) / 10) = ceil(5.8) = 6` réplicas (¡aunque CPU esté en 6%!).
2. Si ahora entra `SIGTERM` sobre esas `8` tareas en vuelo (`drain_timeout = 5s`), ¿qué hace cada worker? Termina las que acaban en `<= 5s` con `ack`, rechaza nuevas de la cola, y hace `requeue` explícito si alguna sigue en curso al vencer los `5s`.
3. Corrige ambos bugs silenciosos en `ps_097_fix_cpu_based_llm_autoscaler` y `ps_098_fix_graceful_shutdown_task_drop`.
