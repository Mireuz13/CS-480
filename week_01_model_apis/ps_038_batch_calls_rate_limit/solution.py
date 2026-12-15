"""Solución de referencia para #38: Batch Calls Without Tripping the Rate Limit."""
from __future__ import annotations

import asyncio
import inspect
import math
import time
from collections import deque
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar, cast

T = TypeVar("T")
R = TypeVar("R")

_EPSILON = 1e-12


@dataclass(frozen=True, slots=True)
class BatchMetrics:
    """Métricas observadas durante la ejecución de un lote con control de cuotas."""

    total_calls: int
    max_in_flight: int
    throttled_waits: int
    total_tokens: int = 0


@dataclass(frozen=True, slots=True)
class BatchResult(Generic[R]):
    """Resultados ordenados del lote junto con sus métricas de ejecución."""

    results: list[R]
    metrics: BatchMetrics


def _validate_positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be an integer >= 1, got {value!r}")
    return value


def estimate_tokens(text: str) -> int:
    """Estima tokens de un texto (~4 caracteres por token; `0` si está vacío)."""
    if not isinstance(text, str):
        raise TypeError(f"text must be str, got {type(text).__name__}")
    if not text:
        return 0
    return (len(text) + 3) // 4


class DualRateLimiter:
    """Limitador asíncrono de ventana móvil que aplica RPM y TPM simultáneamente."""

    max_rpm: int
    max_tpm: int
    window_seconds: float
    throttled_waits: int

    def __init__(
        self,
        *,
        max_rpm: int,
        max_tpm: int,
        window_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], Awaitable[None] | None] = asyncio.sleep,
    ) -> None:
        self.max_rpm = _validate_positive_int(max_rpm, "max_rpm")
        self.max_tpm = _validate_positive_int(max_tpm, "max_tpm")
        if (
            isinstance(window_seconds, bool)
            or not isinstance(window_seconds, (int, float))
            or not math.isfinite(window_seconds)
            or window_seconds <= 0.0
        ):
            raise ValueError(f"window_seconds must be finite and > 0, got {window_seconds!r}")
        self.window_seconds = float(window_seconds)
        self._clock = clock
        self._sleep_fn = sleep_fn
        self._lock = asyncio.Lock()
        self._events: deque[tuple[float, int]] = deque()
        self.throttled_waits = 0

    def _prune(self, now: float) -> None:
        while self._events and (now - self._events[0][0]) >= self.window_seconds - _EPSILON:
            self._events.popleft()

    def _compute_wait_seconds(self, now: float, tokens: int) -> float:
        events_sorted = sorted(self._events, key=lambda entry: entry[0])
        cur_rpm = len(events_sorted)
        cur_tpm = sum(tok for _, tok in events_sorted)

        wake_candidates: list[float] = []
        if cur_rpm >= self.max_rpm:
            overflow_index = cur_rpm - self.max_rpm
            wake_candidates.append(events_sorted[overflow_index][0] + self.window_seconds)

        if cur_tpm + tokens > self.max_tpm:
            remaining_tpm = cur_tpm
            for ts, ev_tokens in events_sorted:
                remaining_tpm -= ev_tokens
                if remaining_tpm + tokens <= self.max_tpm:
                    wake_candidates.append(ts + self.window_seconds)
                    break

        if not wake_candidates:
            return 0.0
        return max(0.0, max(wake_candidates) - now)

    async def acquire(self, tokens: int) -> None:
        """Espera si es necesario hasta disponer de cupo para 1 llamada y `tokens` en la ventana."""
        if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
            raise ValueError(f"tokens must be an integer >= 0, got {tokens!r}")
        if tokens > self.max_tpm:
            raise ValueError(
                f"Single request requires {tokens} tokens, exceeding max_tpm={self.max_tpm}"
            )

        async with self._lock:
            while True:
                now = self._clock()
                self._prune(now)
                cur_rpm = len(self._events)
                cur_tpm = sum(tok for _, tok in self._events)

                if cur_rpm + 1 <= self.max_rpm and cur_tpm + tokens <= self.max_tpm:
                    self._events.append((now, tokens))
                    return

                wait_seconds = self._compute_wait_seconds(now, tokens)
                self.throttled_waits += 1
                maybe_awaitable = self._sleep_fn(wait_seconds)
                if inspect.isawaitable(maybe_awaitable):
                    await maybe_awaitable


async def batch_calls_with_rate_limit(
    prompts: Sequence[T],
    call_fn: Callable[[T], Awaitable[R]],
    *,
    max_concurrency: int,
    max_rpm: int,
    max_tpm: int,
    window_seconds: float = 60.0,
    token_estimator: Callable[[T], int] | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep_fn: Callable[[float], Awaitable[None] | None] = asyncio.sleep,
) -> BatchResult[R]:
    """Procesa `prompts` concurrentemente respetando `Semaphore(max_concurrency)`, RPM y TPM."""
    concurrency = _validate_positive_int(max_concurrency, "max_concurrency")
    limiter = DualRateLimiter(
        max_rpm=max_rpm,
        max_tpm=max_tpm,
        window_seconds=window_seconds,
        clock=clock,
        sleep_fn=sleep_fn,
    )

    estimator: Callable[[T], int]
    if token_estimator is not None:
        estimator = token_estimator
    else:
        estimator = lambda item: estimate_tokens(item if isinstance(item, str) else str(item))  # noqa: E731

    token_counts: list[int] = []
    for idx, prompt in enumerate(prompts):
        tok = estimator(prompt)
        if isinstance(tok, bool) or not isinstance(tok, int) or tok < 0:
            raise ValueError(f"Estimated tokens for prompt[{idx}] must be int >= 0, got {tok!r}")
        if tok > max_tpm:
            raise ValueError(
                f"prompt[{idx}] requires {tok} tokens, exceeding max_tpm={max_tpm}"
            )
        token_counts.append(tok)

    if not prompts:
        return BatchResult(
            results=[],
            metrics=BatchMetrics(total_calls=0, max_in_flight=0, throttled_waits=0, total_tokens=0),
        )

    semaphore = asyncio.Semaphore(concurrency)
    results: list[R | None] = [None] * len(prompts)
    in_flight = 0
    max_in_flight = 0

    async def _run_item(idx: int, prompt: T, tokens: int) -> None:
        nonlocal in_flight, max_in_flight
        async with semaphore:
            await limiter.acquire(tokens)
            in_flight += 1
            if in_flight > max_in_flight:
                max_in_flight = in_flight
            try:
                results[idx] = await call_fn(prompt)
            finally:
                in_flight -= 1

    async with asyncio.TaskGroup() as tg:
        for idx, (prompt, tok) in enumerate(zip(prompts, token_counts, strict=True)):
            tg.create_task(_run_item(idx, prompt, tok))

    return BatchResult(
        results=cast(list[R], results),
        metrics=BatchMetrics(
            total_calls=len(prompts),
            max_in_flight=max_in_flight,
            throttled_waits=limiter.throttled_waits,
            total_tokens=sum(token_counts),
        ),
    )
