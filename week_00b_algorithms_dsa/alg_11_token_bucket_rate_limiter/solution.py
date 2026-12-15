"""Solución de referencia para alg_11: Token Bucket y Sliding Window Rate Limiter."""
from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable


def _validate_non_negative_tokens(tokens: float) -> float:
    if isinstance(tokens, bool) or not math.isfinite(tokens) or tokens < 0.0:
        raise ValueError(f"tokens must be a finite number >= 0, got {tokens!r}.")
    return float(tokens)


def _validate_non_negative_int_tokens(tokens: int) -> int:
    if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
        raise ValueError(f"tokens must be an int >= 0, got {tokens!r}.")
    return tokens


class TokenBucketLimiter:
    """Limitador de tasa por algoritmo Token Bucket con recarga perezosa."""

    def __init__(
        self,
        capacity: float,
        refill_rate_per_sec: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if isinstance(capacity, bool) or not math.isfinite(capacity) or capacity <= 0.0:
            raise ValueError(f"capacity must be finite and > 0, got {capacity!r}.")
        if (
            isinstance(refill_rate_per_sec, bool)
            or not math.isfinite(refill_rate_per_sec)
            or refill_rate_per_sec < 0.0
        ):
            raise ValueError(
                f"refill_rate_per_sec must be finite and >= 0, got {refill_rate_per_sec!r}."
            )
        self._capacity = float(capacity)
        self._refill_rate_per_sec = float(refill_rate_per_sec)
        self._clock = clock
        self._tokens = self._capacity
        self._last_refill = float(clock())

    def _refill(self) -> None:
        now = float(self._clock())
        elapsed = now - self._last_refill
        if elapsed > 0.0:
            self._tokens = min(
                self._capacity,
                self._tokens + elapsed * self._refill_rate_per_sec,
            )
            self._last_refill = now

    @property
    def available_tokens(self) -> float:
        """Recarga según el reloj actual y retorna los tokens disponibles sin consumir."""
        self._refill()
        return self._tokens

    def consume(self, tokens: float = 1) -> bool:
        """Intenta consumir `tokens` del balde sin drenar si la solicitud excede el saldo."""
        amount = _validate_non_negative_tokens(tokens)
        self._refill()
        if amount == 0.0:
            return True
        if amount <= self._tokens:
            self._tokens -= amount
            return True
        return False

    def time_until_available(self, tokens: float = 1) -> float:
        """Retorna los segundos necesarios para cubrir `tokens`."""
        amount = _validate_non_negative_tokens(tokens)
        self._refill()
        if self._tokens >= amount:
            return 0.0
        if amount > self._capacity or self._refill_rate_per_sec == 0.0:
            return math.inf
        return (amount - self._tokens) / self._refill_rate_per_sec


class SlidingWindowRateLimiter:
    """Limitador de tasa por Sliding Window Log ponderado para RPM y TPM."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if isinstance(max_requests, bool) or not isinstance(max_requests, int) or max_requests <= 0:
            raise ValueError(f"max_requests must be an int > 0, got {max_requests!r}.")
        if (
            isinstance(window_seconds, bool)
            or not math.isfinite(window_seconds)
            or window_seconds <= 0.0
        ):
            raise ValueError(f"window_seconds must be finite and > 0, got {window_seconds!r}.")
        self._max_requests = max_requests
        self._window_seconds = float(window_seconds)
        self._clock = clock
        self._events: deque[tuple[float, int]] = deque()
        self._used = 0

    def _evict_expired(self, now: float) -> None:
        cutoff = now - self._window_seconds
        while self._events and self._events[0][0] <= cutoff:
            _, count = self._events.popleft()
            self._used -= count

    def remaining(self) -> int:
        """Evicta eventos expirados y retorna la capacidad disponible en la ventana actual."""
        now = float(self._clock())
        self._evict_expired(now)
        return max(0, self._max_requests - self._used)

    def consume(self, tokens: int = 1) -> bool:
        """Intenta registrar un consumo de `tokens` en la ventana actual."""
        amount = _validate_non_negative_int_tokens(tokens)
        now = float(self._clock())
        self._evict_expired(now)
        if amount == 0:
            return True
        if self._used + amount <= self._max_requests:
            self._events.append((now, amount))
            self._used += amount
            return True
        return False

    def time_until_available(self, tokens: int = 1) -> float:
        """Retorna los segundos hasta que expiren suficientes eventos para aceptar `tokens`."""
        amount = _validate_non_negative_int_tokens(tokens)
        now = float(self._clock())
        self._evict_expired(now)
        current_remaining = self._max_requests - self._used
        if amount <= current_remaining:
            return 0.0
        if amount > self._max_requests:
            return math.inf

        freed = 0
        for ts, count in self._events:
            freed += count
            if current_remaining + freed >= amount:
                return max(0.0, (ts + self._window_seconds) - now)
        return math.inf
