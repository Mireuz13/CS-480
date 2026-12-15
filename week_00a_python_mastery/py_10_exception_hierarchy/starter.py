"""py_10: Jerarquía de Excepciones, Encadenamiento y ExceptionGroup (py_10_exception_hierarchy).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa la jerarquía de excepciones y utilidades respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_10_exception_hierarchy/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NoReturn, TypeVar

T = TypeVar("T")


class AgentError(Exception):
    """Excepción base de errores en sistemas agénticos."""

    retryable: bool = False

    def __init__(self, message: str = "", *, retryable: bool | None = None) -> None:
        raise NotImplementedError("TODO: Implementa AgentError.__init__ en starter.py")


class TransientError(AgentError):
    """Error transitorio apto para reintentos (ej. timeouts, fallos de red, 429)."""

    retryable: bool = True

    def __init__(self, message: str = "", *, retry_after: float | None = None) -> None:
        raise NotImplementedError("TODO: Implementa TransientError.__init__ en starter.py")


class PermanentError(AgentError):
    """Error permanente no recuperable mediante reintentos simples."""

    retryable: bool = False

    def __init__(self, message: str = "") -> None:
        raise NotImplementedError("TODO: Implementa PermanentError.__init__ en starter.py")


class BudgetExceededError(PermanentError):
    """Error permanente cuando el consumo excede el presupuesto asignado."""

    used: float
    limit: float

    def __init__(self, message: str | None = None, *, used: float, limit: float) -> None:
        raise NotImplementedError("TODO: Implementa BudgetExceededError.__init__ en starter.py")


@dataclass(frozen=True, slots=True)
class PartitionedErrors:
    """Resultado de clasificar las hojas de un `ExceptionGroup`."""

    transient: tuple[TransientError, ...]
    permanent: tuple[PermanentError, ...]
    other: tuple[BaseException, ...]


def classify_and_reraise(exc: BaseException, *, context: str = "") -> NoReturn:
    """Clasifica `exc` en la jerarquía `AgentError` y la re-lanza preservando `__cause__`.

    Reglas:
    - Si `exc` ya es `AgentError`, la re-lanza conservando su tipo exacto (añadiendo nota
      si `context` no está vacío).
    - Si `exc` es `TimeoutError` o `ConnectionError`, lanza `TransientError(...) from exc`.
    - Si `exc` es cualquier otro `Exception`, lanza `PermanentError(...) from exc`.
    - Si `exc` es un `BaseException` de control (no `Exception`), lo re-lanza sin envolver.

    Args:
        exc: Excepción original capturada.
        context: Prefijo o contexto opcional para enriquecer el mensaje/nota.
    """
    raise NotImplementedError("TODO: Implementa classify_and_reraise en starter.py")


def execute_with_error_group(tasks: Sequence[Callable[[], T]]) -> list[T]:
    """Ejecuta todas las tareas y agrupa cualquier fallo clasificado en `ExceptionGroup`.

    Args:
        tasks: Secuencia de callables sin argumentos.

    Returns:
        Lista de resultados si todas las tareas tienen éxito.

    Raises:
        ExceptionGroup: Con las instancias `AgentError` clasificadas si falló >= 1 tarea.
    """
    raise NotImplementedError("TODO: Implementa execute_with_error_group en starter.py")


def partition_exception_group(
    exc_group: BaseExceptionGroup[BaseException],
) -> PartitionedErrors:
    """Separa un `ExceptionGroup` (incluidos grupos anidados) usando `except*`.

    Args:
        exc_group: Grupo de excepciones a clasificar.

    Returns:
        `PartitionedErrors` con tuplas `transient`, `permanent` y `other`.
    """
    raise NotImplementedError("TODO: Implementa partition_exception_group en starter.py")


def should_retry_group(exc_group: BaseExceptionGroup[BaseException]) -> bool:
    """Retorna `True` solo si el grupo tiene errores transitorios y cero permanentes/otros."""
    raise NotImplementedError("TODO: Implementa should_retry_group en starter.py")
