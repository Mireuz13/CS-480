# PS-095 · Run Agent Workers Off a Work Queue (`agent_work_queue_workers`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Procesar tareas de agentes directamente tras un HTTP request o haciendo `pop` destructivo pierde trabajo cuando un worker sufre timeout o falla a mitad del turno.

## Contrato Técnico
Implementa en `starter.py`:
1. `AgentWorkQueue`:
   - `enqueue(task_id, payload)`: encola con `attempts=0` si no está duplicado.
   - `lease(worker_id, *, now, visibility_timeout=30.0) -> QueuedTask | None`: extrae el siguiente ítem disponible incrementando `attempts += 1` y registrando `lease_expires_at = now + visibility_timeout`.
   - `ack(task_id)`: confirma finalización exitosa y remueve de `in_flight`.
   - `nack(task_id, error)`: falla explícita -> si `attempts < max_attempts` reencola en `pending`; si `attempts >= max_attempts` envía a `dead_letter_queue`.
   - `reclaim_expired(now)`: recupera tareas en vuelo cuyo `lease_expires_at <= now` hacia `pending` (o DLQ si ya agotaron `max_attempts`).
2. `async process_queue_with_workers(...)` ejecutando workers concurrentes hasta vaciar cola o mover irrecuperables a DLQ.
