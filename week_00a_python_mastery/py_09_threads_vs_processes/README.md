# `py_09` — Threads vs. Processes: I/O-Bound vs. CPU-Bound y el GIL (`py_09_threads_vs_processes`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Elegir y ejecutar correctamente pools concurrentes según la naturaleza de la carga: `ThreadPoolExecutor` / `asyncio` para tareas *I/O-bound* y `ProcessPoolExecutor` con funciones *top-level* picklables para tareas *CPU-bound*, preservando orden y manejando errores por ítem.

## ¿Qué se rompe en producción sin esto?
En Python con GIL, lanzar cómputo intensivo en `ThreadPoolExecutor` serializa la CPU y degrada la latencia del event loop principal. A la inversa, pasar una `lambda` o un *closure* a `ProcessPoolExecutor` revienta con `PicklingError` / `AttributeError`, y usar `as_completed` sin mapear índices desordena silenciosamente las respuestas del lote.

```text
  Lote de Tareas [0, 1, 2]
        │
        ├── I/O-bound (red/disco) ──► ThreadPoolExecutor / asyncio + Semaphore
        │
        └── CPU-bound (hashing)   ──► ProcessPoolExecutor (solo fn top-level picklable)
                                            │
              as_completed(future_to_idx) ──┴──► Reensamblaje [idx=0, idx=1, idx=2]
                                                 + TaskResult(ok=False, value=fallback)
```

## Contrato de Funciones (`starter.py`)

1. `@dataclass(frozen=True, slots=True) class TaskResult(Generic[R])`
   - Campos: `index: int`, `ok: bool`, `value: R | None = None`, `error_type: str | None = None`, `error_message: str | None = None`.

2. `compute_iterated_sha256(task: tuple[bytes, int]) -> str`
   - Función *top-level* picklable para carga *CPU-bound*.
   - Recibe `(payload, rounds)` (`rounds >= 1`, lanza `ValueError` si `rounds < 1`), aplica `hashlib.sha256` iterativamente `rounds` veces y retorna el digest hexadecimal.

3. `run_io_bound_threads(fn: Callable[[T], R], items: Sequence[T], *, max_workers: int = 4, fallback_value: R | None = None) -> list[TaskResult[R]]`
   - Ejecuta `fn(item)` en `ThreadPoolExecutor(max_workers=max_workers)` recolectando con `concurrent.futures.as_completed`.
   - Valida `max_workers >= 1` (`ValueError` si no). Preserva el orden original de `items`.
   - Si un future falla con `Exception`, registra `ok=False`, `value=fallback_value`, `error_type` y `error_message` sin abortar el resto del lote.

4. `async def run_io_bound_async(fn: Callable[[T], Awaitable[R]], items: Sequence[T], *, max_concurrency: int = 4, fallback_value: R | None = None) -> list[TaskResult[R]]`
   - Ejecuta corrutinas *I/O-bound* con `asyncio.TaskGroup` y `asyncio.Semaphore(max_concurrency)` (`max_concurrency >= 1`).
   - Preserva orden original y captura fallos por ítem en `TaskResult` (nunca traga `asyncio.CancelledError`).

5. `run_cpu_bound_processes(fn: Callable[[T], R], items: Sequence[T], *, max_workers: int = 2, fallback_value: R | None = None) -> list[TaskResult[R]]`
   - Valida `max_workers >= 1` (`ValueError` si no) y verifica con `pickle.dumps(fn)` que `fn` sea serializable (lanza `TypeError` descriptivo si es una `lambda` o *closure* local).
   - Ejecuta el lote en `ProcessPoolExecutor(max_workers=max_workers)` preservando orden y aislando excepciones por ítem en `TaskResult`.

## Casos Borde que tu Código Debe Resistir
- Tareas donde los últimos elementos terminan más rápido que los primeros: el resultado final debe mantener exactamente el orden `[0, 1, ..., n-1]`.
- Pasarle una `lambda` o función anidada a `run_cpu_bound_processes`: debe fallar rápido con `TypeError` explicando el requisito de *picklability* en `ProcessPoolExecutor`.
- Lotes con fallos parciales (ej. un ítem lanza `ValueError`): los demás ítems deben completar y el ítem fallido debe usar `fallback_value`.
- Secuencia de entrada vacía `[]`: retorna `[]` sin abrir pools innecesarios.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_09_threads_vs_processes/test_solution.py -v
```
