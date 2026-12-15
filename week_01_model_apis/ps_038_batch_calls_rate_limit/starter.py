"""#38: Batch Calls Without Tripping the Rate Limit (ps_038_batch_calls_rate_limit).

Semana: week_01_model_apis
Modo: implement | Stack: agent | Dificultad: medium

Implementa el estimador, el limitador dual RPM+TPM por ventana móvil y el ejecutor
por lotes asíncrono respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_01_model_apis/ps_038_batch_calls_rate_limit/test_solution.py -v
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")
R = TypeVar("R")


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


def estimate_tokens(text: str) -> int:
    """Estima tokens de un texto (~4 caracteres por token; `0` si está vacío)."""
    raise NotImplementedError("TODO: Implementa estimate_tokens en starter.py")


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
        """Inicializa el limitador validando cuotas positivas y dependencias inyectables."""
        raise NotImplementedError("TODO: Implementa DualRateLimiter.__init__ en starter.py")

    async def acquire(self, tokens: int) -> None:
        """Espera si es necesario hasta disponer de cupo para 1 llamada y `tokens` en la ventana."""
        raise NotImplementedError("TODO: Implementa DualRateLimiter.acquire en starter.py")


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
    """Procesa `prompts` concurrentemente respetando `Semaphore(max_concurrency)`, RPM y TPM.

    Reglas:
    - Valida parámetros positivos (`max_concurrency >= 1`, `max_rpm >= 1`, `max_tpm >= 1`,
      `window_seconds > 0`).
    - Pre-calcula y valida que ningún ítem tenga `tokens < 0` o `tokens > max_tpm`.
    - Adquiere primero `asyncio.Semaphore(max_concurrency)` y luego `DualRateLimiter.acquire(tokens)`.
    - Preserva el orden exacto de `prompts` en `BatchResult.results` y registra `BatchMetrics`.
    """
    raise NotImplementedError("TODO: Implementa batch_calls_with_rate_limit en starter.py")
