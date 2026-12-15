"""py_09: Threads vs. Processes: I/O-Bound vs. CPU-Bound (py_09_threads_vs_processes).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa las utilidades de ejecución paralela respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_09_threads_vs_processes/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")
R = TypeVar("R")


@dataclass(frozen=True, slots=True)
class TaskResult(Generic[R]):
    """Resultado estructurado e indexado de una tarea ejecutada en lote."""

    index: int
    ok: bool
    value: R | None = None
    error_type: str | None = None
    error_message: str | None = None


def compute_iterated_sha256(task: tuple[bytes, int]) -> str:
    """Función top-level picklable que ejecuta `rounds` iteraciones de SHA-256 sobre `payload`.

    Args:
        task: Tupla `(payload, rounds)` con `rounds >= 1`.

    Returns:
        Representación hexadecimal del hash final.

    Raises:
        ValueError: Si `rounds < 1`.
    """
    raise NotImplementedError("TODO: Implementa compute_iterated_sha256 en starter.py")


def run_io_bound_threads(
    fn: Callable[[T], R],
    items: Sequence[T],
    *,
    max_workers: int = 4,
    fallback_value: R | None = None,
) -> list[TaskResult[R]]:
    """Ejecuta `fn` sobre `items` usando `ThreadPoolExecutor` preservando el orden original.

    Si un ítem lanza `Exception`, retorna `TaskResult(index=i, ok=False, value=fallback_value, ...)`
    sin abortar el lote.

    Args:
        fn: Función síncrona I/O-bound.
        items: Secuencia de entradas.
        max_workers: Número máximo de hilos (>= 1).
        fallback_value: Valor opcional a registrar cuando un ítem falla.

    Returns:
        Lista de `TaskResult[R]` ordenada por índice `0..len(items)-1`.
    """
    raise NotImplementedError("TODO: Implementa run_io_bound_threads en starter.py")


async def run_io_bound_async(
    fn: Callable[[T], Awaitable[R]],
    items: Sequence[T],
    *,
    max_concurrency: int = 4,
    fallback_value: R | None = None,
) -> list[TaskResult[R]]:
    """Ejecuta `fn(item)` con `asyncio.TaskGroup` y `asyncio.Semaphore(max_concurrency)`.

    Preserva el orden de `items` y encapsula excepciones `Exception` por ítem en `TaskResult`
    (sin capturar `asyncio.CancelledError`).

    Args:
        fn: Corrutina I/O-bound por ítem.
        items: Secuencia de entradas.
        max_concurrency: Límite de concurrencia (>= 1).
        fallback_value: Valor opcional cuando un ítem falla.

    Returns:
        Lista ordenada de `TaskResult[R]`.
    """
    raise NotImplementedError("TODO: Implementa run_io_bound_async en starter.py")


def run_cpu_bound_processes(
    fn: Callable[[T], R],
    items: Sequence[T],
    *,
    max_workers: int = 2,
    fallback_value: R | None = None,
) -> list[TaskResult[R]]:
    """Ejecuta `fn` sobre `items` usando `ProcessPoolExecutor` preservando el orden original.

    Reglas:
    - Valida `max_workers >= 1` (`ValueError` si no).
    - Verifica previamente con `pickle.dumps(fn)` que `fn` es picklable; si falla (ej. lambda
      o closure local), lanza `TypeError` descriptivo antes de lanzar procesos.
    - Si un ítem falla dentro del proceso worker, registra `TaskResult(ok=False, value=fallback_value, ...)`.

    Args:
        fn: Función top-level picklable CPU-bound.
        items: Secuencia de entradas picklables.
        max_workers: Número máximo de procesos worker (>= 1).
        fallback_value: Valor opcional cuando un ítem falla.

    Returns:
        Lista ordenada de `TaskResult[R]`.
    """
    raise NotImplementedError("TODO: Implementa run_cpu_bound_processes en starter.py")
