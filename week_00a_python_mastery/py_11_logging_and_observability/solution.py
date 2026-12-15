"""Solución de referencia para py_11: Logging JSON y Observabilidad."""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, TextIO

trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
span_id_var: ContextVar[str | None] = ContextVar("span_id", default=None)

_STANDARD_RECORD_ATTRS: frozenset[str] = (
    frozenset(logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys())
    | {"message", "asctime", "taskName"}
)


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
    """Establece `trace_id_var` y `span_id_var` restaurándolos mediante tokens."""
    resolved_trace = trace_id if trace_id is not None else (trace_id_var.get() or uuid.uuid4().hex[:16])
    resolved_span = span_id if span_id is not None else uuid.uuid4().hex[:12]

    trace_token = trace_id_var.set(resolved_trace)
    span_token = span_id_var.set(resolved_span)
    try:
        yield TraceContext(trace_id=resolved_trace, span_id=resolved_span)
    finally:
        span_id_var.reset(span_token)
        trace_id_var.reset(trace_token)


class JsonFormatter(logging.Formatter):
    """Formateador JSON estructurado en una línea que nunca muta `LogRecord`."""

    def format(self, record: logging.LogRecord) -> str:
        """Serializa `record` a una sola línea JSON incluyendo contexto y extras."""
        timestamp = datetime.fromtimestamp(record.created, tz=UTC).isoformat()
        payload: dict[str, Any] = {
            "timestamp": timestamp,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": trace_id_var.get(),
            "span_id": span_id_var.get(),
        }

        extra_fields = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _STANDARD_RECORD_ATTRS and not key.startswith("_")
        }
        if extra_fields:
            payload["extra"] = extra_fields

        if record.exc_info is not None:
            payload["exception"] = self.formatException(record.exc_info)
        elif record.exc_text is not None:
            payload["exception"] = record.exc_text

        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_json_logger(
    name: str,
    *,
    level: int = logging.INFO,
    stream: TextIO | None = None,
) -> logging.Logger:
    """Configura un logger JSON aislado (`propagate=False`) sin handlers duplicados."""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    for existing in list(logger.handlers):
        logger.removeHandler(existing)
        existing.close()

    handler = logging.StreamHandler(stream)
    handler.setLevel(level)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    return logger
