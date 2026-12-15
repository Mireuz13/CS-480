"""alg_11: Token Bucket y Sliding Window Rate Limiter (alg_11_token_bucket_rate_limiter).

Semana: week_00b_algorithms_dsa
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `TokenBucketLimiter` y `SlidingWindowRateLimiter` con reloj inyectable determinista.
Ejecuta:
    uv run pytest week_00b_algorithms_dsa/alg_11_token_bucket_rate_limiter/test_solution.py -v
"""
from __future__ import annotations

import time
from collections.abc import Callable


class TokenBucketLimiter:
    """Limitador de tasa por algoritmo Token Bucket con recarga perezosa (lazy refill).

    Soporta límites de RPM (consume(1)) o TPM (consume(num_tokens)).
    """

    def __init__(
        self,
        capacity: float,
        refill_rate_per_sec: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Inicializa el balde lleno con capacidad máxima y tasa de recarga por segundo.

        Args:
            capacity: Capacidad máxima de tokens del balde (`> 0`, finito).
            refill_rate_per_sec: Tokens añadidos por segundo (`>= 0`, finito).
            clock: Función de reloj sin argumentos que retorna segundos actuales.

        Raises:
            ValueError: Si `capacity <= 0`, `refill_rate_per_sec < 0` o no son finitos.
        """
        raise NotImplementedError("TODO: Implementa TokenBucketLimiter.__init__ en starter.py")

    @property
    def available_tokens(self) -> float:
        """Recarga según el reloj actual y retorna los tokens disponibles sin consumir."""
        raise NotImplementedError("TODO: Implementa TokenBucketLimiter.available_tokens en starter.py")

    def consume(self, tokens: float = 1) -> bool:
        """Intenta consumir `tokens` del balde.

        Si no hay suficientes tokens, retorna `False` sin descontar tokens del balde.
        """
        raise NotImplementedError("TODO: Implementa TokenBucketLimiter.consume en starter.py")

    def time_until_available(self, tokens: float = 1) -> float:
        """Retorna los segundos necesarios para que haya al menos `tokens` disponibles."""
        raise NotImplementedError("TODO: Implementa TokenBucketLimiter.time_until_available en starter.py")


class SlidingWindowRateLimiter:
    """Limitador de tasa por Sliding Window Log ponderado para RPM y TPM."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Inicializa el limitador de ventana deslizante.

        Args:
            max_requests: Cuota máxima permitida dentro de `window_seconds` (`int > 0`).
            window_seconds: Duración de la ventana en segundos (`> 0`, finito).
            clock: Función de reloj inyectable.

        Raises:
            ValueError: Si `max_requests <= 0` (o `bool`) o `window_seconds <= 0`/no finito.
        """
        raise NotImplementedError("TODO: Implementa SlidingWindowRateLimiter.__init__ en starter.py")

    def remaining(self) -> int:
        """Evicta eventos expirados y retorna la capacidad disponible en la ventana actual."""
        raise NotImplementedError("TODO: Implementa SlidingWindowRateLimiter.remaining en starter.py")

    def consume(self, tokens: int = 1) -> bool:
        """Intenta registrar un consumo de `tokens` en la ventana actual.

        Los intentos rechazados NO deben añadirse al log ni consumir cuota.
        """
        raise NotImplementedError("TODO: Implementa SlidingWindowRateLimiter.consume en starter.py")

    def time_until_available(self, tokens: int = 1) -> float:
        """Retorna los segundos hasta que expiren suficientes eventos para aceptar `tokens`."""
        raise NotImplementedError(
            "TODO: Implementa SlidingWindowRateLimiter.time_until_available en starter.py"
        )
