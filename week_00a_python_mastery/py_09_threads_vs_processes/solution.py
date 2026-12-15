"""Solución de referencia para py_09: Threads vs. Processes."""
from __future__ import annotations

import asyncio
import concurrent.futures
import hashlib
import pickle
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar, cast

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
    """Ejecuta `rounds` iteraciones de SHA-256 sobre `payload` en proceso worker."""
    payload, rounds = task
    if rounds < 1:
        raise ValueError(f"rounds must be >= 1, got {rounds}")
    digest = payload
    for _ in range(rounds):
        digest = hashlib.sha256(digest).digest()
    return digest.hex()


def _collect_executor_results(
    executor: concurrent.futures.Executor,
    fn: Callable[[T], R],
    items: Sequence[T],
    fallback_value: R | None,
) -> list[TaskResult[R]]:
    """Envía todos los ítems a un Executor y reconstruye resultados en orden original."""
    results: list[TaskResult[R] | None] = [None] * len(items)
    future_to_index: dict[concurrent.futures.Future[R], int] = {
        executor.submit(fn, item): idx for idx, item in enumerate(items)
    }

    for future in concurrent.futures.as_completed(future_to_index):
        idx = future_to_index[future]
        try:
            value = future.result()
            results[idx] = TaskResult(index=idx, ok=True, value=value)
        except Exception as exc:
            results[idx] = TaskResult(
                index=idx,
                ok=False,
                value=fallback_value,
                error_type=type(exc).__name__,
                error_message=str(exc),
            )

    return cast(list[TaskResult[R]], results)


def run_io_bound_threads(
    fn: Callable[[T], R],
    items: Sequence[T],
    *,
    max_workers: int = 4,
    fallback_value: R | None = None,
) -> list[TaskResult[R]]:
    """Ejecuta un lote I/O-bound en `ThreadPoolExecutor` preservando orden y errores."""
    if max_workers < 1:
        raise ValueError(f"max_workers must be >= 1, got {max_workers}")
    if not items:
        return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        return _collect_executor_results(executor, fn, items, fallback_value)


async def run_io_bound_async(
    fn: Callable[[T], Awaitable[R]],
    items: Sequence[T],
    *,
    max_concurrency: int = 4,
    fallback_value: R | None = None,
) -> list[TaskResult[R]]:
    """Ejecuta un lote I/O-bound en `asyncio.TaskGroup` acotado por `Semaphore`."""
    if max_concurrency < 1:
        raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency}")
    if not items:
        return []

    semaphore = asyncio.Semaphore(max_concurrency)
    results: list[TaskResult[R] | None] = [None] * len(items)

    async def _run_item(idx: int, item: T) -> None:
        async with semaphore:
            try:
                value = await fn(item)
                results[idx] = TaskResult(index=idx, ok=True, value=value)
            except Exception as exc:
                results[idx] = TaskResult(
                    index=idx,
                    ok=False,
                    value=fallback_value,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )

    async with asyncio.TaskGroup() as tg:
        for idx, item in enumerate(items):
            tg.create_task(_run_item(idx, item))

    return cast(list[TaskResult[R]], results)


def run_cpu_bound_processes(
    fn: Callable[[T], R],
    items: Sequence[T],
    *,
    max_workers: int = 2,
    fallback_value: R | None = None,
) -> list[TaskResult[R]]:
    """Ejecuta un lote CPU-bound en `ProcessPoolExecutor` validando picklability de `fn`."""
    if max_workers < 1:
        raise ValueError(f"max_workers must be >= 1, got {max_workers}")

    try:
        pickle.dumps(fn)
    except (pickle.PicklingError, TypeError, AttributeError) as exc:
        raise TypeError(
            f"CPU-bound worker function must be top-level and picklable for ProcessPoolExecutor: {exc}"
        ) from exc

    if not items:
        return []

    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as executor:
        return _collect_executor_results(executor, fn, items, fallback_value)
