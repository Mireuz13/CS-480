# `w00_03` — Concurrencia Asíncrona con Timeouts Individuales (`w00_03_async_timeouts`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `stack` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Ejecutar $N$ tareas asíncronas concurrentemente mediante `asyncio.gather` y `asyncio.wait_for`, aislando cada expiración o excepción en un resultado estructurado sin abortar ni bloquear al resto.

## ¿Qué se rompe en producción sin esto?
Cuando un agente consulta 5 herramientas o fuentes RAG en paralelo con `asyncio.gather(...)` sin aislar fallos ni aplicar *timeout* por tarea, una sola herramienta colgada retiene todo el lote indefinidamente y una excepción individual cancela resultados válidos ya completados.

```text
  tasks = [t0 (10ms), t1 (500ms), t2 (error), t3 (20ms), t4 (500ms)]   timeout=60ms
            │            │            │           │            │
            ▼            ▼            ▼           ▼            ▼
       asyncio.gather + asyncio.wait_for(..., timeout=0.06) por tarea
            │            │            │           │            │
            ▼            ▼            ▼           ▼            ▼
         [ok(0),    timeout(1),   error(2),    ok(3),     timeout(4)]   (orden preservado, ~60ms total)
```

## Contrato de Tipos y Funciones (`starter.py`)

1. `TaskOutcome[T]` (`@dataclass(frozen=True, slots=True)`, *ya definido en `starter.py`*):
   - `index: int`: posición original de la tarea en `tasks`.
   - `status: Literal["ok", "timeout", "error"]`.
   - `value: T | None = None`: resultado retornado si `status == "ok"`.
   - `error: str | None = None`: descripción del error o timeout si `status != "ok"`.

2. `async def run_with_individual_timeouts(tasks: Sequence[Callable[[], Awaitable[T]] | Awaitable[T]], timeout_seconds: float) -> list[TaskOutcome[T]]`:
   - Si `timeout_seconds` es booleano, `NaN` o `<= 0`, cierra cualquier corrutina pendiente en `tasks` y lanza `ValueError`.
   - Si `tasks` está vacío, retorna `[]`.
   - Acepta tanto fábricas sin argumentos (`Callable[[], Awaitable[T]]`) como awaitables/corrutinas directas.
   - Ejecuta todas las tareas concurrentemente con `asyncio.gather`, aplicando `asyncio.wait_for(..., timeout=timeout_seconds)` de forma individual.
   - Retorna `list[TaskOutcome[T]]` en el **mismo orden** de entrada (`0 .. len(tasks) - 1`).

## Casos Borde que tu Código Debe Resistir
- Una tarea rápida al final (`index=4`) termina antes que una lenta al inicio (`index=0`): la salida conserva el orden `[0, 1, 2, 3, 4]`.
- Múltiples tareas lentas expiran simultáneamente en `~timeout_seconds` (no $k \times \text{timeout}$).
- Una fábrica síncrona que falla antes de retornar corrutina o una corrutina que lanza `RuntimeError` quedan reportadas en `status="error"` sin tumbar a las demás.
- La cancelación externa (`asyncio.CancelledError`) sobre la tarea padre **no** se silencia como `status="error"`: debe propagarse limpiamente.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_03_async_timeouts/test_solution.py -v
```
