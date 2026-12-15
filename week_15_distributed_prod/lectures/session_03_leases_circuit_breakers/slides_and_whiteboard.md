# Sesión 03 — Elección de Líder con Leases y Circuit Breakers con Backoff

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_099_leader_election_with_lease`, `ps_100_retry_backoff_circuit_breaker`, `minilab_15_resilient_worker_service`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Dos pesadillas distribuidas:
1. Dos instancias del cron-scheduler de tu agente creen ser el líder al mismo tiempo (*split-brain*) porque el líder original pausó 15s por GC, perdió su lock y despertó creyendo seguir mandando -> **ejecutan pagos/campañas por duplicado** (`ps_099`).
2. Un proveedor LLM cae devolviendo HTTP `503`. Todos tus workers reintentan **en bucle inmediato sin backoff ni disyuntor**, bombardeando al upstream con $50\times$ más tráfico (*retry storm / thundering herd*) e impidiendo que se recupere (`ps_100`).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Fencing Tokens & Circuit Breaker 3-Estados

```mermaid
stateDiagram-v2
    [*] --> Closed: "Normal: permite paso"
    Closed --> Open: "failure_count >= failure_threshold"
    Open --> HalfOpen: "elapsed >= recovery_timeout"
    HalfOpen --> Closed: "probe_success >= success_threshold"
    HalfOpen --> Open: "probe falla"
```

Y para **Elección de Líder sin Split-Brain (`ps_099`)**:
- Todo lease otorga `(holder_id, fencing_token monotónico, expires_at)`.
- Cuando cambia el liderazgo (por expiración o renuncia), **`fencing_token` sube estrictamente (`1 -> 2 -> 3`)**.
- El almacenamiento o cola destino **rechaza cualquier escritura con un `fencing_token < max_seen_token`** (bloqueando líderes zombies que despierten tarde!).

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Lease & Fencing (`ps_099`):**
   - `acquire(candidate_id, ttl, now)`: si no hay lease activo o `now >= lease.expires_at`, asigna al candidato incrementando `fencing_token += 1`.
   - `renew(candidate_id, expected_token, ttl, now)`: solo extiende `expires_at` si el titular y token siguen siendo los actuales y el lease aún no expiró!
   - `validate_fenced_write(token)`: bloquea operaciones de titulares zombie obsoletos (`token < current_epoch`).
2. **Exponential Backoff + Jitter + Circuit Breaker (`ps_100`):**
   - Backoff exponencial con *Full Jitter*: $t_k \le \min(\text{max\_delay}, \text{base} \cdot 2^k)$ evita oleadas sincronizadas (*thundering herd*).
   - Clasificar errores: reintentar **solo errores transitorios** (`429`, `502/503/504`, `Timeout`), nunca errores fatales de cliente (`400`, `401`).
   - En estado `OPEN`, el disyuntor **falla rápido sin llamar al downstream**; en `HALF_OPEN`, deja pasar únicamente sonda(s) limitada(s) para verificar recuperación antes de cerrar de nuevo.
3. **Servicio Resiliente Completo (`minilab_15`):** unir work queue + warmup probes + queue autoscaler + graceful shutdown + leader lease + circuit breaker!

> **Estudiante IA Escéptico:** *"Si mi líder verifica `if lease.still_valid_locally(): write_to_db()` antes de escribir, ¿por qué necesito además un `fencing_token` en el backend?"*
> **Profesor Senior:** *"Porque entre tu línea `if lease.still_valid_locally()` y la llegada del paquete TCP a la base de datos puede haber un pause de GC de 12 segundos o congestión de red. Para cuando el paquete llega, **otro líder ya ganó el lease**! Sin un `fencing_token` monotónico verificado del lado del recurso, el zombie sobrescribe datos silenciosamente."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Falta de `fencing_token` (*zombie leader pause*)** | Antiguo líder bloqueado en GC/swap escribe después de expirar su TTL | Contador monotónico incrementado por elección + validación del token al mutar estado |
| **Retries sincronizados sin jitter ni límite** | 500 clientes reintentan todos exactamente a `2.0s, 4.0s, 8.0s`, tumbando el servicio al recuperarse | Backoff acotado con jitter aleatorio determinista (`rng`) + respeto a `4xx` no reintentables |
| **Flood en `HALF_OPEN` concurrente** | Al abrirse el paso de prueba, 200 requests paralelos golpean el backend todavía frágil | Permitir únicamente `half_open_max_calls` (ej. 1–2 probes) bloqueando los demás hasta cerrar circuito |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Líder A tiene `fencing_token = 7`. Se congela `15s`, el TTL de `10s` expira, y Líder B adquiere el lease con `fencing_token = 8` escribiendo en disco. Luego Líder A despierta y manda una escritura con `token = 7`.
1. ¿Qué debe hacer el recurso de almacenamiento? Rechazar la escritura de A porque `7 < 8` (`StaleFencingTokenError`).
2. Implementa `ps_099_leader_election_with_lease`, `ps_100_retry_backoff_circuit_breaker` y corona el módulo integrando todo en `minilab_15_resilient_worker_service`.
