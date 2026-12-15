"""#03: Retry a Failed Model Call (ps_003_retry_failed_model_call).

Semana: week_01_model_apis
Modo: implement | Stack: stdlib | Dificultad: easy

Implementa las funciones de clasificación, backoff con Full Jitter y motores de
reintento síncrono y asíncrono respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_01_model_apis/ps_003_retry_failed_model_call/test_solution.py -v
"""
from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import TypeVar

T = TypeVar("T")

RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})
PERMANENT_STATUS_CODES: frozenset[int] = frozenset({400, 401, 403, 404})


class ModelCallError(Exception):
    """Excepción base para errores HTTP/API en llamadas a un modelo."""

    status_code: int | None

    def __init__(self, status_code: int | None = None, message: str | None = None) -> None:
        self.status_code = status_code
        detail = message if message is not None else f"Model call failed (status_code={status_code})"
        super().__init__(detail)


class TransientModelError(ModelCallError):
    """Error transitorio reintentable (ej. 429, 500, 502, 503, 504)."""

    retry_after: float | None

    def __init__(
        self,
        status_code: int | None = None,
        retry_after: float | None = None,
        message: str | None = None,
    ) -> None:
        self.retry_after = float(retry_after) if retry_after is not None else None
        detail = (
            message
            if message is not None
            else f"Transient model error (status_code={status_code}, retry_after={self.retry_after})"
        )
        super().__init__(status_code=status_code, message=detail)


class PermanentModelError(ModelCallError):
    """Error fatal no reintentable (ej. 400, 401, 403, 404)."""

    def __init__(self, status_code: int | None = None, message: str | None = None) -> None:
        detail = (
            message
            if message is not None
            else f"Permanent model error (status_code={status_code})"
        )
        super().__init__(status_code=status_code, message=detail)


def parse_retry_after(
    value: float | int | str | None,
    *,
    now: datetime | None = None,
) -> float | None:
    """Parsea un valor `Retry-After` numérico o fecha HTTP RFC 7231 a segundos positivos.

    Retorna `None` si `value` es `None`, no es válido o representa una espera `<= 0`.
    """
    raise NotImplementedError("TODO: Implementa parse_retry_after en starter.py")


def classify_status_error(
    status_code: int,
    *,
    retry_after: float | int | str | None = None,
    message: str | None = None,
) -> ModelCallError:
    """Clasifica un código HTTP en `TransientModelError` o `PermanentModelError`."""
    raise NotImplementedError("TODO: Implementa classify_status_error en starter.py")


def is_retryable_error(exc: BaseException) -> tuple[bool, float | None]:
    """Determina si una excepción es reintentable y extrae su `retry_after` opcional.

    Reglas:
    - `TransientModelError`: reintentable, con su `retry_after` saneado.
    - `PermanentModelError`: no reintentable `(False, None)`.
    - `TimeoutError` / `ConnectionError`: reintentable `(True, None)`.
    - Excepciones con atributo entero `.status_code`: reintentable si está en
      `RETRYABLE_STATUS_CODES` (extrayendo opcionalmente `.retry_after` o header `retry-after`).
    - Cualquier otra excepción: no reintentable `(False, None)`.
    """
    raise NotImplementedError("TODO: Implementa is_retryable_error en starter.py")


def compute_backoff_delay(
    attempt: int,
    *,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    retry_after: float | None = None,
    rng: random.Random | None = None,
) -> float:
    """Calcula el tiempo de espera con Exponential Backoff + Full Jitter y piso `Retry-After`.

    Fórmula:
        cap = min(max_delay, base_delay * (2 ** attempt))
        jitter = rng.uniform(0.0, cap)
        delay = max(jitter, retry_after) si retry_after es positivo, si no jitter
    """
    raise NotImplementedError("TODO: Implementa compute_backoff_delay en starter.py")


def retry_model_call(
    fn: Callable[[], T],
    *,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    sleep_fn: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
) -> T:
    """Ejecuta `fn()` reintentando fallos transitorios hasta `max_retries` veces."""
    raise NotImplementedError("TODO: Implementa retry_model_call en starter.py")


async def async_retry_model_call(
    fn: Callable[[], Awaitable[T]],
    *,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    sleep_fn: Callable[[float], Awaitable[None] | None] = asyncio.sleep,
    rng: random.Random | None = None,
) -> T:
    """Versión asíncrona de `retry_model_call` con `sleep_fn` y `rng` inyectables."""
    raise NotImplementedError("TODO: Implementa async_retry_model_call en starter.py")
