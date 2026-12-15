"""Solución de referencia para py_10: Jerarquía de Excepciones y ExceptionGroup."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NoReturn, TypeVar

T = TypeVar("T")


class AgentError(Exception):
    """Excepción base de errores en sistemas agénticos."""

    retryable: bool = False

    def __init__(self, message: str = "", *, retryable: bool | None = None) -> None:
        super().__init__(message)
        if retryable is not None:
            self.retryable = retryable


class TransientError(AgentError):
    """Error transitorio apto para reintentos."""

    retryable: bool = True

    def __init__(self, message: str = "", *, retry_after: float | None = None) -> None:
        super().__init__(message, retryable=True)
        self.retry_after = retry_after


class PermanentError(AgentError):
    """Error permanente no recuperable mediante reintentos simples."""

    retryable: bool = False

    def __init__(self, message: str = "") -> None:
        super().__init__(message, retryable=False)


class BudgetExceededError(PermanentError):
    """Error permanente cuando el consumo excede el presupuesto asignado."""

    used: float
    limit: float

    def __init__(self, message: str | None = None, *, used: float, limit: float) -> None:
        resolved_msg = message if message is not None else f"Budget exceeded: used={used}, limit={limit}"
        super().__init__(resolved_msg)
        self.used = used
        self.limit = limit


@dataclass(frozen=True, slots=True)
class PartitionedErrors:
    """Resultado de clasificar las hojas de un `ExceptionGroup`."""

    transient: tuple[TransientError, ...]
    permanent: tuple[PermanentError, ...]
    other: tuple[BaseException, ...]


def classify_and_reraise(exc: BaseException, *, context: str = "") -> NoReturn:
    """Clasifica `exc` en `AgentError` y la re-lanza preservando `__cause__`."""
    if isinstance(exc, AgentError):
        if context:
            exc.add_note(context)
        raise exc

    if not isinstance(exc, Exception):
        raise exc

    detail = f"{context}: {exc}" if context else str(exc)
    if isinstance(exc, (TimeoutError, ConnectionError)):
        raise TransientError(detail) from exc

    raise PermanentError(detail) from exc


def execute_with_error_group(tasks: Sequence[Callable[[], T]]) -> list[T]:
    """Ejecuta todas las tareas y agrupa fallos clasificados en `ExceptionGroup`."""
    results: list[T] = []
    errors: list[AgentError] = []

    for idx, task in enumerate(tasks):
        try:
            results.append(task())
        except Exception as exc:
            try:
                classify_and_reraise(exc, context=f"task[{idx}]")
            except AgentError as classified:
                errors.append(classified)

    if errors:
        raise ExceptionGroup("Parallel execution failed", errors)

    return results


def _flatten_group(group: BaseExceptionGroup[BaseException]) -> list[BaseException]:
    """Aplana recursivamente todas las excepciones hoja de un `BaseExceptionGroup`."""
    leaves: list[BaseException] = []
    for err in group.exceptions:
        if isinstance(err, BaseExceptionGroup):
            leaves.extend(_flatten_group(err))
        else:
            leaves.append(err)
    return leaves


def partition_exception_group(
    exc_group: BaseExceptionGroup[BaseException],
) -> PartitionedErrors:
    """Separa un `ExceptionGroup` en errores transitorios, permanentes y otros con `except*`."""
    transient: list[TransientError] = []
    permanent: list[PermanentError] = []
    other: list[BaseException] = []

    try:
        raise exc_group
    except* TransientError as eg:
        for err in _flatten_group(eg):
            if isinstance(err, TransientError):
                transient.append(err)
    except* PermanentError as eg:
        for err in _flatten_group(eg):
            if isinstance(err, PermanentError):
                permanent.append(err)
    except* BaseException as eg:
        other.extend(_flatten_group(eg))

    return PartitionedErrors(
        transient=tuple(transient),
        permanent=tuple(permanent),
        other=tuple(other),
    )


def should_retry_group(exc_group: BaseExceptionGroup[BaseException]) -> bool:
    """Retorna `True` solo si existen errores transitorios y ningún permanente u otro."""
    report = partition_exception_group(exc_group)
    return bool(report.transient) and not report.permanent and not report.other
