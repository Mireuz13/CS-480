"""py_08: Primitivas asyncio: TaskGroup, Semaphore, Queue y Cancelación (py_08_asyncio_primitives).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa las corrutinas públicas respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_08_asyncio_primitives/test_solution.py -v
"""
from __future__ import annotations

import typing
from collections.abc import Awaitable, Callable, Iterable, Sequence

T = typing.TypeVar("T")
R = typing.TypeVar("R")


async def gather_with_concurrency_limit(
    tasks: Sequence[Callable[[], Awaitable[T]]],
    max_concurrency: int,
) -> list[T]:
    """Ejecuta `tasks` con `asyncio.TaskGroup` acotado por `asyncio.Semaphore(max_concurrency)`.

    Reglas:
    - Si `max_concurrency < 1`, lanza `ValueError`.
    - Nunca deben ejecutarse más de `max_concurrency` corrutinas simultáneamente.
    - Los resultados deben devolverse en el mismo orden en que aparecen en `tasks`.

    Args:
        tasks: Secuencia de callables sin argumentos que retornan un awaitable.
        max_concurrency: Límite máximo de tareas simultáneas (>= 1).

    Returns:
        Lista de resultados en el orden original de `tasks`.
    """
    raise NotImplementedError("TODO: Implementa gather_with_concurrency_limit en starter.py")


async def run_producer_consumer(
    items: Iterable[T],
    worker_fn: Callable[[T], Awaitable[R]],
    *,
    num_workers: int = 2,
    max_queue_size: int = 0,
) -> list[R]:
    """Ejecuta un pipeline productor-consumidor usando `asyncio.Queue` y `asyncio.TaskGroup`.

    Reglas:
    - Valida `num_workers >= 1` y `max_queue_size >= 0` (`ValueError` si no).
    - El productor inserta `(indice, item)` y al terminar envía `num_workers` sentinelas `None`.
    - Cada worker llama `queue.task_done()` en bloque `finally` por cada elemento extraído.
    - Retorna la lista de resultados en el orden original de `items`.

    Args:
        items: Elementos a procesar.
        worker_fn: Corrutina procesadora por elemento.
        num_workers: Cantidad de consumidores concurrentes.
        max_queue_size: Capacidad máxima de la cola (`0` = sin límite).

    Returns:
        Resultados ordenados según la secuencia de entrada.
    """
    raise NotImplementedError("TODO: Implementa run_producer_consumer en starter.py")


async def run_cancellable_task(
    work: Callable[[], Awaitable[T]],
    on_cancel: Callable[[], Awaitable[None] | None],
    on_finally: Callable[[], Awaitable[None] | None] | None = None,
) -> T:
    """Ejecuta `work` asegurando limpieza ante `CancelledError` sin tragar la cancelación.

    Reglas:
    - Si ocurre `asyncio.CancelledError`, ejecuta `on_cancel()` (haciendo `await` si es
      awaitable) y vuelve a lanzar (`raise`) el `CancelledError`.
    - Si se provee `on_finally`, se ejecuta siempre en `finally:` (síncrono o asíncrono).

    Args:
        work: Fábrica de la corrutina principal.
        on_cancel: Callback ejecutado únicamente cuando la tarea es cancelada.
        on_finally: Callback opcional ejecutado siempre al salir.

    Returns:
        El valor retornado por `work()` si completa sin error ni cancelación.
    """
    raise NotImplementedError("TODO: Implementa run_cancellable_task en starter.py")


async def run_with_timeout(
    work: Callable[[], Awaitable[T]],
    timeout_seconds: float,
    on_cancel: Callable[[], Awaitable[None] | None] | None = None,
) -> T:
    """Ejecuta `work` bajo `asyncio.timeout(timeout_seconds)` ejecutando `on_cancel` si expira.

    Reglas:
    - Si `timeout_seconds <= 0`, lanza `ValueError`.
    - Si expira el timeout, `on_cancel` debe haberse ejecutado y debe propagarse `TimeoutError`.
    - Si la tarea se cancela externamente, `on_cancel` se ejecuta y se propaga `CancelledError`.

    Args:
        work: Fábrica de la corrutina principal.
        timeout_seconds: Tiempo máximo en segundos (> 0).
        on_cancel: Callback opcional en caso de cancelación o timeout.

    Returns:
        Resultado de `work()`.
    """
    raise NotImplementedError("TODO: Implementa run_with_timeout en starter.py")
