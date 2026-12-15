"""Solución de referencia para #03: Retry a Failed Model Call."""
from __future__ import annotations

import asyncio
import inspect
import math
import random
import time
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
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
    """Parsea un valor `Retry-After` numérico o fecha HTTP RFC 7231 a segundos positivos."""
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        numeric = float(value)
        return numeric if math.isfinite(numeric) and numeric > 0.0 else None

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            numeric = float(text)
        except ValueError:
            try:
                parsed_dt = parsedate_to_datetime(text)
            except (TypeError, ValueError):
                return None
            if parsed_dt.tzinfo is None:
                parsed_dt = parsed_dt.replace(tzinfo=UTC)
            reference = now if now is not None else datetime.now(UTC)
            if reference.tzinfo is None:
                reference = reference.replace(tzinfo=UTC)
            delta = (parsed_dt - reference).total_seconds()
            return delta if math.isfinite(delta) and delta > 0.0 else None
        else:
            return numeric if math.isfinite(numeric) and numeric > 0.0 else None

    return None


def classify_status_error(
    status_code: int,
    *,
    retry_after: float | int | str | None = None,
    message: str | None = None,
) -> ModelCallError:
    """Clasifica un código HTTP en `TransientModelError` o `PermanentModelError`."""
    if isinstance(status_code, bool) or not isinstance(status_code, int):
        raise TypeError(f"status_code must be an int, got {type(status_code).__name__}")

    if status_code in RETRYABLE_STATUS_CODES:
        parsed_ra = parse_retry_after(retry_after)
        return TransientModelError(status_code=status_code, retry_after=parsed_ra, message=message)

    return PermanentModelError(status_code=status_code, message=message)


def _extract_raw_retry_after(exc: BaseException) -> float | int | str | None:
    direct = getattr(exc, "retry_after", None)
    if isinstance(direct, (int, float, str)) and not isinstance(direct, bool):
        return direct
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if isinstance(headers, Mapping):
        for key in ("retry-after", "Retry-After"):
            if key in headers:
                raw_header = headers[key]
                if isinstance(raw_header, (int, float, str)) and not isinstance(raw_header, bool):
                    return raw_header
    return None


def is_retryable_error(exc: BaseException) -> tuple[bool, float | None]:
    """Determina si una excepción es reintentable y extrae su `retry_after` opcional."""
    if isinstance(exc, TransientModelError):
        return True, parse_retry_after(exc.retry_after)
    if isinstance(exc, PermanentModelError):
        return False, None
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True, None

    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int) and not isinstance(status_code, bool):
        if status_code in RETRYABLE_STATUS_CODES:
            return True, parse_retry_after(_extract_raw_retry_after(exc))
        return False, None

    return False, None


def compute_backoff_delay(
    attempt: int,
    *,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    retry_after: float | None = None,
    rng: random.Random | None = None,
) -> float:
    """Calcula espera con Exponential Backoff + Full Jitter y piso `Retry-After`."""
    if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 0:
        raise ValueError(f"attempt must be an int >= 0, got {attempt!r}")
    if base_delay < 0.0 or not math.isfinite(base_delay):
        raise ValueError(f"base_delay must be finite and >= 0.0, got {base_delay}")
    if max_delay < 0.0 or not math.isfinite(max_delay):
        raise ValueError(f"max_delay must be finite and >= 0.0, got {max_delay}")

    cap = min(max_delay, base_delay * (2**attempt))
    active_rng = rng if rng is not None else random.Random()
    jitter_delay = active_rng.uniform(0.0, cap)
    parsed_ra = parse_retry_after(retry_after)
    if parsed_ra is not None:
        return max(jitter_delay, parsed_ra)
    return jitter_delay


def _validate_retry_params(max_retries: int, base_delay: float, max_delay: float) -> None:
    if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
        raise ValueError(f"max_retries must be an int >= 0, got {max_retries!r}")
    if base_delay < 0.0 or not math.isfinite(base_delay):
        raise ValueError(f"base_delay must be finite and >= 0.0, got {base_delay}")
    if max_delay < 0.0 or not math.isfinite(max_delay):
        raise ValueError(f"max_delay must be finite and >= 0.0, got {max_delay}")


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
    _validate_retry_params(max_retries, base_delay, max_delay)
    active_rng = rng if rng is not None else random.Random()

    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as exc:
            retryable, retry_after = is_retryable_error(exc)
            if not retryable or attempt == max_retries:
                raise
            delay = compute_backoff_delay(
                attempt,
                base_delay=base_delay,
                max_delay=max_delay,
                retry_after=retry_after,
                rng=active_rng,
            )
            sleep_fn(delay)

    raise AssertionError("Unreachable")  # pragma: no cover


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
    _validate_retry_params(max_retries, base_delay, max_delay)
    active_rng = rng if rng is not None else random.Random()

    for attempt in range(max_retries + 1):
        try:
            return await fn()
        except Exception as exc:
            retryable, retry_after = is_retryable_error(exc)
            if not retryable or attempt == max_retries:
                raise
            delay = compute_backoff_delay(
                attempt,
                base_delay=base_delay,
                max_delay=max_delay,
                retry_after=retry_after,
                rng=active_rng,
            )
            maybe_awaitable = sleep_fn(delay)
            if inspect.isawaitable(maybe_awaitable):
                await maybe_awaitable

    raise AssertionError("Unreachable")  # pragma: no cover
