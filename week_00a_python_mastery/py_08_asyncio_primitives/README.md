# `py_08` — Primitivas `asyncio`: `TaskGroup`, `Semaphore`, `Queue` y Cancelación Segura (`py_08_asyncio_primitives`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Dominar la concurrencia estructurada en Python 3.11+ usando `asyncio.TaskGroup`, `asyncio.Semaphore`, `asyncio.Queue` (productor-consumidor con sentinelas) y manejo seguro de `asyncio.CancelledError` sin tragar cancelaciones.

## ¿Qué se rompe en producción sin esto?
Un agente que dispara 50 llamadas concurrentes a APIs con `asyncio.gather` sin semáforo satura el *rate limit* (`429`). Peor aún: si una corrutina captura `except Exception:` (o `except asyncio.CancelledError:`) y no re-lanza `CancelledError`, deja tareas huérfanas bloqueadas impidiendo apagar el servicio o cancelar *timeouts*.

```text
  Productor ──► Queue(maxsize=K) ──► [Worker 1] ─┐
                 │  + N sentinelas               ├─► TaskGroup (falla rápida / cierre limpio)
                 └── (None * N)  ──► [Worker N] ─┘
                                                       │
                      Si task.cancel() ocurre:         ▼
                      cleanup() ──► raise CancelledError (NUNCA tragarlo)
```

## Contrato de Funciones (`starter.py`)

1. `async def gather_with_concurrency_limit(tasks: Sequence[Callable[[], Awaitable[T]]], max_concurrency: int) -> list[T]`
   - Valida `max_concurrency >= 1` (lanza `ValueError` si no).
   - Ejecuta todas las tareas usando `asyncio.TaskGroup` y un `asyncio.Semaphore(max_concurrency)` garantizando que nunca haya más de `max_concurrency` corrutinas activas simultáneamente.
   - Retorna los resultados en el **mismo orden de entrada** (incluso si las últimas tareas terminan antes que las primeras).

2. `async def run_producer_consumer(items: Iterable[T], worker_fn: Callable[[T], Awaitable[R]], *, num_workers: int = 2, max_queue_size: int = 0) -> list[R]`
   - Valida `num_workers >= 1` y `max_queue_size >= 0` (`ValueError` si no).
   - Coordina un productor y `num_workers` consumidores mediante `asyncio.Queue(maxsize=max_queue_size)` dentro de `asyncio.TaskGroup`.
   - Usa sentinelas `None` (uno por worker) para cerrar todos los consumidores limpiamente y llama `queue.task_done()` en cada ítem procesado (incluido el sentinela).
   - Retorna los resultados preservando el orden original de `items`.

3. `async def run_cancellable_task(work: Callable[[], Awaitable[T]], on_cancel: Callable[[], Awaitable[None] | None], on_finally: Callable[[], Awaitable[None] | None] | None = None) -> T`
   - Ejecuta `await work()`.
   - Si ocurre `asyncio.CancelledError`, ejecuta `on_cancel` (síncrono o asíncrono) y **siempre re-lanza `CancelledError`**.
   - Si se provee `on_finally`, lo ejecuta siempre al finalizar (éxito, excepción normal o cancelación).

4. `async def run_with_timeout(work: Callable[[], Awaitable[T]], timeout_seconds: float, on_cancel: Callable[[], Awaitable[None] | None] | None = None) -> T`
   - Valida `timeout_seconds > 0` (`ValueError` si no).
   - Usa `asyncio.timeout(timeout_seconds)` junto a `run_cancellable_task`: un timeout lanza `TimeoutError` tras ejecutar `on_cancel`, mientras que una cancelación externa conserva `asyncio.CancelledError`.

## Casos Borde que tu Código Debe Resistir
- Lista de tareas o iterable vacío (`[]`) -> retorna `[]` sin colgarse esperando sentinelas.
- Fallo en un consumidor mientras el productor está bloqueado por *backpressure* (`max_queue_size=1`): `TaskGroup` cancela al productor sin *deadlock* y propaga `ExceptionGroup`.
- Tareas con duraciones inversas al índice (la tarea 0 demora más que la tarea 2): el resultado conserva el orden `[0, 1, 2]`.
- `CancelledError` con callback de limpieza `async`: debe esperar la limpieza y luego re-lanzar `CancelledError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_08_asyncio_primitives/test_solution.py -v
```
