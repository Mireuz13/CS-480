"""Solución de referencia para py_08: Primitivas asyncio."""
from __future__ import annotations

import asyncio
import inspect
from collections.abc import Awaitable, Callable, Iterable, Sequence
from typing import TypeVar, cast

T = TypeVar("T")
R = TypeVar("R")


async def _maybe_await(callback: Callable[[], Awaitable[None] | None]) -> None:
    """Ejecuta `callback` y hace `await` únicamente si el retorno es awaitable."""
    result = callback()
    if inspect.isawaitable(result):
        await result


async def gather_with_concurrency_limit(
    tasks: Sequence[Callable[[], Awaitable[T]]],
    max_concurrency: int,
) -> list[T]:
    """Ejecuta tareas concurrentes acotadas por `Semaphore` dentro de `TaskGroup`."""
    if max_concurrency < 1:
        raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency}")
    if not tasks:
        return []

    semaphore = asyncio.Semaphore(max_concurrency)
    results: list[T | None] = [None] * len(tasks)

    async def _worker(index: int, task_factory: Callable[[], Awaitable[T]]) -> None:
        async with semaphore:
            results[index] = await task_factory()

    async with asyncio.TaskGroup() as tg:
        for idx, factory in enumerate(tasks):
            tg.create_task(_worker(idx, factory))

    return cast(list[T], results)


async def run_producer_consumer(
    items: Iterable[T],
    worker_fn: Callable[[T], Awaitable[R]],
    *,
    num_workers: int = 2,
    max_queue_size: int = 0,
) -> list[R]:
    """Ejecuta un pipeline productor-consumidor con `asyncio.Queue` y sentinelas."""
    if num_workers < 1:
        raise ValueError(f"num_workers must be >= 1, got {num_workers}")
    if max_queue_size < 0:
        raise ValueError(f"max_queue_size must be >= 0, got {max_queue_size}")

    queue: asyncio.Queue[tuple[int, T] | None] = asyncio.Queue(maxsize=max_queue_size)
    results_by_index: dict[int, R] = {}
    total_items = 0

    async def _producer() -> None:
        nonlocal total_items
        for idx, item in enumerate(items):
            total_items = idx + 1
            await queue.put((idx, item))
        for _ in range(num_workers):
            await queue.put(None)

    async def _consumer() -> None:
        while True:
            entry = await queue.get()
            try:
                if entry is None:
                    return
                idx, item = entry
                results_by_index[idx] = await worker_fn(item)
            finally:
                queue.task_done()

    async with asyncio.TaskGroup() as tg:
        tg.create_task(_producer())
        for _ in range(num_workers):
            tg.create_task(_consumer())

    return [results_by_index[i] for i in range(total_items)]


async def run_cancellable_task(
    work: Callable[[], Awaitable[T]],
    on_cancel: Callable[[], Awaitable[None] | None],
    on_finally: Callable[[], Awaitable[None] | None] | None = None,
) -> T:
    """Ejecuta limpieza en cancelación y siempre re-lanza `asyncio.CancelledError`."""
    try:
        return await work()
    except asyncio.CancelledError:
        await _maybe_await(on_cancel)
        raise
    finally:
        if on_finally is not None:
            await _maybe_await(on_finally)


async def run_with_timeout(
    work: Callable[[], Awaitable[T]],
    timeout_seconds: float,
    on_cancel: Callable[[], Awaitable[None] | None] | None = None,
) -> T:
    """Aplica `asyncio.timeout` permitiendo limpieza ante cancelación por timeout o externa."""
    if timeout_seconds <= 0:
        raise ValueError(f"timeout_seconds must be > 0, got {timeout_seconds}")

    async with asyncio.timeout(timeout_seconds):
        if on_cancel is None:
            return await work()
        return await run_cancellable_task(work, on_cancel=on_cancel)
