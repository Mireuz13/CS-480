# PS-050 · Fan Out Concurrent Workers and Merge Deterministically (`fan_out_workers_and_merge`)

> **Modalidad:** `implement` · **Categoría:** `live` (verificable 100% offline con workers async mock) · **Dificultad:** `medium`

## Problema
Lanzar 10 subagentes en paralelo reduce latencia $N\times$, pero introduce dos trampas: exceder límites de concurrencia (`429`) y producir salidas distintas según qué worker responde primero por la red.

## Contrato Técnico
Implementa en `starter.py`:
- `async def fan_out_and_merge(tasks, worker, *, max_concurrency=3) -> MergedFanoutResult`:
  1. Ejecuta `worker.run(task)` concurrentemente respetando `asyncio.Semaphore(max_concurrency)`.
  2. Independientemente de qué subtarea termine antes o después, ordena y fusiona resultados según `task.index` ascendente.
  3. Deduplica hallazgos equivalentes (`claim` normalizado en minúsculas/espacios simples), conservando el **mayor `confidence`** (desempate por menor `first_index`) y uniendo las `sources` únicas en orden determinista.
  4. Retorna `MergedFanoutResult` con `findings`, `tasks_completed` y `sources_total`.
