"""py_11: Logging Estructurado JSON y Propagación de ContextVar (py_11_logging_and_observability).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa las primitivas de observabilidad respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_11_logging_and_observability/test_solution.py -v
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TextIO

trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
span_id_var: ContextVar[str | None] = ContextVar("span_id", default=None)


@dataclass(frozen=True, slots=True)
class TraceContext:
    """Identificadores activos de traza y span dentro de un contexto."""

    trace_id: str
    span_id: str


@contextmanager
def trace_context(
    trace_id: str | None = None,
    span_id: str | None = None,
) -> Iterator[TraceContext]:
    """Establece `trace_id_var` y `span_id_var` y los restaura exactamente al salir.

    Reglas:
    - Si `trace_id is None`, reutiliza `trace_id_var.get()` si ya existe o genera uno nuevo.
    - Si `span_id is None`, genera un identificador único de span.
    - Usa tokens y `.reset(token)` en `finally:` para soportar anidamiento y corrutinas.

    Args:
        trace_id: Identificador de traza opcional.
        span_id: Identificador de span opcional.

    Yields:
        `TraceContext` activo dentro del bloque `with`.
    """
    raise NotImplementedError("TODO: Implementa trace_context en starter.py")


class JsonFormatter(logging.Formatter):
    """Formateador de logging que emite una sola línea JSON válida sin mutar `LogRecord`.

    Esquema de salida:
    - `timestamp`: ISO-8601 UTC derivado de `record.created`.
    - `level`: `record.levelname`.
    - `logger`: `record.name`.
    - `message`: `record.getMessage()`.
    - `trace_id`: valor actual de `trace_id_var.get()`.
    - `span_id`: valor actual de `span_id_var.get()`.
    - `extra` (si existen campos extra en el registro): dict con dichos campos.
    - `exception` (si `record.exc_info` está presente): traceback formateado.
    """

    def format(self, record: logging.LogRecord) -> str:
        """Formatea `record` como una línea JSON sin modificar ninguno de sus atributos."""
        raise NotImplementedError("TODO: Implementa JsonFormatter.format en starter.py")


def configure_json_logger(
    name: str,
    *,
    level: int = logging.INFO,
    stream: TextIO | None = None,
) -> logging.Logger:
    """Configura y devuelve un logger con `JsonFormatter` sin propagación ni duplicados.

    Args:
        name: Nombre del logger.
        level: Nivel mínimo de logging.
        stream: Stream destino opcional (ej. `io.StringIO` en tests o `sys.stderr`).

    Returns:
        Instancia configurada de `logging.Logger`.
    """
    raise NotImplementedError("TODO: Implementa configure_json_logger en starter.py")
