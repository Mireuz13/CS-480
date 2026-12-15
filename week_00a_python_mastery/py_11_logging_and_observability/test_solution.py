"""Suite determinista pytest para py_11: Logging JSON y Observabilidad.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import asyncio
import importlib.util
import io
import json
import logging
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
trace_id_var = mod.trace_id_var
span_id_var = mod.span_id_var
TraceContext = mod.TraceContext
trace_context = mod.trace_context
JsonFormatter = mod.JsonFormatter
configure_json_logger = mod.configure_json_logger


def test_json_formatter_outputs_single_valid_json_line_with_fields() -> None:
    stream = io.StringIO()
    logger = configure_json_logger("cs480.test.basic", stream=stream)

    with trace_context(trace_id="trace-001", span_id="span-abc") as ctx:
        assert isinstance(ctx, TraceContext)
        assert ctx.trace_id == "trace-001"
        assert ctx.span_id == "span-abc"
        logger.info("Completed step %d", 3, extra={"tokens": 128, "cache_hit": True})

    raw = stream.getvalue().strip()
    assert "\n" not in raw
    parsed = json.loads(raw)
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "cs480.test.basic"
    assert parsed["message"] == "Completed step 3"
    assert parsed["trace_id"] == "trace-001"
    assert parsed["span_id"] == "span-abc"
    assert parsed["extra"] == {"tokens": 128, "cache_hit": True}
    assert "timestamp" in parsed


def test_trace_context_resets_nested_and_prevents_leakage() -> None:
    assert trace_id_var.get() is None
    assert span_id_var.get() is None

    with trace_context(trace_id="outer-trace", span_id="outer-span"):
        assert trace_id_var.get() == "outer-trace"
        assert span_id_var.get() == "outer-span"

        with trace_context(span_id="inner-span") as inner:
            assert inner.trace_id == "outer-trace"
            assert trace_id_var.get() == "outer-trace"
            assert span_id_var.get() == "inner-span"

        assert trace_id_var.get() == "outer-trace"
        assert span_id_var.get() == "outer-span"

    assert trace_id_var.get() is None
    assert span_id_var.get() is None


def test_trace_context_resets_even_when_exception_occurs() -> None:
    class _SimulatedStepError(Exception):
        pass

    with pytest.raises(_SimulatedStepError):
        with trace_context(trace_id="err-trace", span_id="err-span"):
            assert trace_id_var.get() == "err-trace"
            raise _SimulatedStepError("boom")

    assert trace_id_var.get() is None
    assert span_id_var.get() is None


def test_json_formatter_does_not_mutate_log_record() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="agent.core",
        level=logging.WARNING,
        pathname=__file__,
        lineno=10,
        msg="Token usage %s",
        args=("high",),
        exc_info=None,
    )
    record.model = "gemini-4"
    snapshot_dict = dict(record.__dict__)

    with trace_context(trace_id="immutable-test", span_id="sp-1"):
        line = formatter.format(record)

    parsed = json.loads(line)
    assert parsed["message"] == "Token usage high"
    assert parsed["extra"] == {"model": "gemini-4"}
    assert record.__dict__ == snapshot_dict
    assert "message" not in record.__dict__
    assert "trace_id" not in record.__dict__


def test_multi_handler_logger_keeps_plain_formatter_intact() -> None:
    json_stream = io.StringIO()
    plain_stream = io.StringIO()
    logger = logging.getLogger("cs480.test.multihandler")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.handlers.clear()

    h_json = logging.StreamHandler(json_stream)
    h_json.setFormatter(JsonFormatter())
    h_plain = logging.StreamHandler(plain_stream)
    h_plain.setFormatter(logging.Formatter("%(levelname)s|%(message)s"))

    logger.addHandler(h_json)
    logger.addHandler(h_plain)

    with trace_context(trace_id="tr-multi", span_id="sp-multi"):
        logger.info("hello %s", "world", extra={"latency_ms": 9})

    json_payload = json.loads(json_stream.getvalue().strip())
    assert json_payload["trace_id"] == "tr-multi"
    assert json_payload["extra"] == {"latency_ms": 9}
    assert plain_stream.getvalue().strip() == "INFO|hello world"


def test_json_formatter_handles_multiline_messages_exceptions_and_non_json_extras() -> None:
    stream = io.StringIO()
    logger = configure_json_logger("cs480.test.exc", stream=stream)

    with trace_context(trace_id="tr-exc", span_id="sp-exc"):
        try:
            raise ValueError("bad payload")
        except ValueError:
            logger.exception("line1\nline2", extra={"artifact_path": Path("/tmp/report.json")})

    raw = stream.getvalue().strip()
    assert "\n" not in raw
    parsed = json.loads(raw)
    assert parsed["level"] == "ERROR"
    assert parsed["message"] == "line1\nline2"
    assert parsed["extra"] == {"artifact_path": "/tmp/report.json"}
    assert "ValueError: bad payload" in parsed["exception"]


async def test_concurrent_asyncio_tasks_do_not_cross_contaminate_trace_id() -> None:
    stream = io.StringIO()
    logger = configure_json_logger("cs480.test.async", stream=stream)

    async def worker(worker_trace: str, steps: int) -> None:
        with trace_context(trace_id=worker_trace):
            for step in range(steps):
                await asyncio.sleep(0)
                assert trace_id_var.get() == worker_trace
                logger.info("tick", extra={"step": step, "expected_trace": worker_trace})

    async with asyncio.TaskGroup() as tg:
        tg.create_task(worker("trace-alpha", 4))
        tg.create_task(worker("trace-beta", 4))
        tg.create_task(worker("trace-gamma", 4))

    lines = [json.loads(line) for line in stream.getvalue().strip().splitlines()]
    assert len(lines) == 12
    for entry in lines:
        assert entry["trace_id"] == entry["extra"]["expected_trace"]
    assert trace_id_var.get() is None


async def test_asyncio_child_tasks_inherit_parent_trace_without_mutating_siblings() -> None:
    stream = io.StringIO()
    logger = configure_json_logger("cs480.test.inherit", stream=stream)

    async def child(child_span: str) -> None:
        with trace_context(span_id=child_span):
            await asyncio.sleep(0)
            logger.info("child event")

    with trace_context(trace_id="parent-trace", span_id="parent-span"):
        async with asyncio.TaskGroup() as tg:
            tg.create_task(child("child-1"))
            tg.create_task(child("child-2"))
        assert span_id_var.get() == "parent-span"
        logger.info("parent done")

    lines = [json.loads(line) for line in stream.getvalue().strip().splitlines()]
    assert len(lines) == 3
    assert all(item["trace_id"] == "parent-trace" for item in lines)
    assert {item["span_id"] for item in lines} == {"child-1", "child-2", "parent-span"}
