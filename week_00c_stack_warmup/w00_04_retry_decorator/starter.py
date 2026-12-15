"""w00_04: Decorador @retry con Backoff Exponencial (w00_04_retry_decorator).

Semana: week_00c_stack_warmup
Modo: implement | Stack: stack | Dificultad: warmup

Implementa el decorador parametrizado `retry`.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_04_retry_decorator/test_solution.py -v
"""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import ParamSpec, Protocol, TypeVar

P = ParamSpec("P")
R_co = TypeVar("R_co", covariant=True)


class RetryDecorator(Protocol):
    """Protocolo de un decorador que preserva la firma `Callable[P, R_co]`."""

    def __call__(self, func: Callable[P, R_co]) -> Callable[P, R_co]: ...


def retry(
    max_attempts: int = 3,
    backoff_base: float = 1.0,
    retry_on: tuple[type[BaseException], ...] = (Exception,),
    sleep_fn: Callable[[float], None] = time.sleep,
) -> RetryDecorator:
    """Decorador parametrizado que reintenta con *exponential backoff*.

    Args:
        max_attempts: Número máximo de intentos totales (>= 1).
            Por ejemplo, `max_attempts=4` (1 inicial + 3 reintentos) con
            `backoff_base=1.0` duerme `1.0`, `2.0`, `4.0` segundos antes de fallar.
        backoff_base: Segundos base para el backoff (`backoff_base * (2 ** intento)`).
        retry_on: Tupla no vacía de tipos de excepción reintentables.
        sleep_fn: Función de espera inyectable (por defecto `time.sleep`).

    Returns:
        Decorador que envuelve la función preservando metadatos con `@functools.wraps`.
    """
    raise NotImplementedError("TODO: Implementa retry en starter.py")
