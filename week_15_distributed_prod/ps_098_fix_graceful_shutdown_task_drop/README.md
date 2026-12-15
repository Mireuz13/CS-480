# PS-098 · Fix the Worker That Drops Its Task on Shutdown (`fix_graceful_shutdown_task_drop`)

> **Modalidad:** `debug` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
`starter.py` funciona cuando se apaga en reposo, pero **destruye y pierde tareas en vuelo** cuando recibe una señal de cierre (`shutdown_event.set()`) mientras los workers están procesando un turno:
1. Cancela las tareas del worker inmediatamente en lugar de dejar que terminen dentro de `drain_timeout_seconds`.
2. Si alguna tarea tarda más allá de `drain_timeout_seconds`, la deja perdida sin reencolarla explícitamente en la cola (`requeued`).

## Contrato Técnico
Repara `run_graceful_worker` en `starter.py`:
1. Deja de tomar tareas nuevas de inmediato apenas se activa `shutdown_event`.
2. Permite completar la tarea actualmente en vuelo esperando hasta `drain_timeout_seconds` mediante `asyncio.wait_for`/`asyncio.shield`.
3. Confirma en `completed_ids` las tareas que finalizan dentro de `drain_timeout_seconds`, y reencola limpiamente en `queue` (`requeued_ids`) cualquier tarea que siga abierta tras expirar `drain_timeout_seconds` (**cero tareas perdidas**).
