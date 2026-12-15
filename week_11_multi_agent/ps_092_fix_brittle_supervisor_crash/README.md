# PS-092 · Fix Brittle Supervisor Failure Crash (`fix_brittle_supervisor_crash`)

> **Modalidad:** `debug` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
`starter.py` funciona perfectamente cuando todos los subagentes responden bien y a tiempo. Sin embargo, en producción presenta un **bug frágil de orquestación**:
1. Usa `asyncio.gather(...)` sin aislar excepciones ni manejar timeouts por worker: cuando **1 solo worker** lanza `RuntimeError` o queda colgado (`TimeoutError`), el supervisor entero colapsa y pierde el trabajo válido de los otros $N-1$ workers.
2. Tampoco reintenta errores transitorios dentro de `max_retries`.

## Contrato Técnico
Corrige `run_supervised_batch` en `starter.py` para que:
1. Aplique `per_worker_timeout` individual mediante `asyncio.wait_for` sin tumbar al resto.
2. Reintente un worker fallido hasta `max_retries` veces antes de declararlo fallido.
3. Capture éxitos en `report.succeeded` y errores en `report.failed` con el nombre de excepción y mensaje.
4. Determine `overall_status`:
   - `"complete"`: todos los workers tuvieron éxito (`len(failed) == 0`).
   - `"degraded"`: al menos un éxito y al menos un fallo.
   - `"failed"`: todos fallaron (`len(succeeded) == 0` cuando `tasks` no está vacío).
