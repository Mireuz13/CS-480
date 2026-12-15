"""Suite determinista pytest para py_10: Jerarquía de Excepciones y ExceptionGroup.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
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
AgentError = mod.AgentError
TransientError = mod.TransientError
PermanentError = mod.PermanentError
BudgetExceededError = mod.BudgetExceededError
PartitionedErrors = mod.PartitionedErrors
classify_and_reraise = mod.classify_and_reraise
execute_with_error_group = mod.execute_with_error_group
partition_exception_group = mod.partition_exception_group
should_retry_group = mod.should_retry_group


def test_exception_hierarchy_inheritance_and_attributes() -> None:
    transient = TransientError("rate limited", retry_after=1.5)
    permanent = PermanentError("invalid schema")
    budget = BudgetExceededError(used=1250.0, limit=1000.0)

    assert isinstance(transient, AgentError)
    assert transient.retryable is True
    assert transient.retry_after == 1.5

    assert isinstance(permanent, AgentError)
    assert permanent.retryable is False

    assert isinstance(budget, PermanentError)
    assert isinstance(budget, AgentError)
    assert budget.retryable is False
    assert budget.used == 1250.0
    assert budget.limit == 1000.0
    assert "1250.0" in str(budget)


def test_classify_and_reraise_transient_preserves_cause() -> None:
    original = TimeoutError("upstream timed out")
    with pytest.raises(TransientError) as exc_info:
        classify_and_reraise(original, context="llm_call")

    raised = exc_info.value
    assert raised.__cause__ is original
    assert raised.retryable is True
    assert "llm_call" in str(raised)


@pytest.mark.parametrize(
    "raw_exc",
    [
        ValueError("bad json"),
        KeyError("missing key"),
        FileNotFoundError("/no/such/file"),
        PermissionError("denied"),
    ],
)
def test_classify_and_reraise_permanent_preserves_cause(raw_exc: Exception) -> None:
    with pytest.raises(PermanentError) as exc_info:
        classify_and_reraise(raw_exc, context="tool_exec")

    raised = exc_info.value
    assert raised.__cause__ is raw_exc
    assert raised.retryable is False


def test_classify_and_reraise_preserves_existing_agent_error() -> None:
    budget_err = BudgetExceededError("token cap hit", used=500, limit=400)
    with pytest.raises(BudgetExceededError) as exc_info:
        classify_and_reraise(budget_err, context="step_3")

    assert exc_info.value is budget_err
    assert exc_info.value.used == 500
    assert "step_3" in getattr(exc_info.value, "__notes__", [])


def test_execute_with_error_group_success_path() -> None:
    results = execute_with_error_group([lambda: 10, lambda: 20, lambda: 30])
    assert results == [10, 20, 30]


def test_execute_with_error_group_collects_all_failures_with_causes() -> None:
    t_err = ConnectionResetError("peer reset")
    v_err = ValueError("invalid arg")

    def fail_conn() -> int:
        raise t_err

    def fail_val() -> int:
        raise v_err

    with pytest.raises(ExceptionGroup) as exc_info:
        execute_with_error_group([lambda: 1, fail_conn, fail_val])

    group = exc_info.value
    assert len(group.exceptions) == 2
    assert isinstance(group.exceptions[0], TransientError)
    assert group.exceptions[0].__cause__ is t_err
    assert isinstance(group.exceptions[1], PermanentError)
    assert group.exceptions[1].__cause__ is v_err


def test_partition_exception_group_handles_nested_groups() -> None:
    t1 = TransientError("429")
    t2 = TransientError("503")
    b1 = BudgetExceededError(used=11, limit=10)
    raw = RuntimeError("unclassified")

    nested = ExceptionGroup(
        "outer",
        [
            ExceptionGroup("inner", [t1, b1]),
            t2,
            raw,
        ],
    )
    report = partition_exception_group(nested)
    assert isinstance(report, PartitionedErrors)
    assert report.transient == (t1, t2)
    assert report.permanent == (b1,)
    assert report.other == (raw,)


def test_should_retry_group_decision_matrix() -> None:
    only_transient = ExceptionGroup("retryable", [TransientError("a"), TransientError("b")])
    mixed = ExceptionGroup("mixed", [TransientError("a"), BudgetExceededError(used=2, limit=1)])
    transient_plus_raw = ExceptionGroup("mixed_raw", [TransientError("a"), KeyError("k")])
    only_permanent = ExceptionGroup("fatal", [PermanentError("bad")])

    assert should_retry_group(only_transient) is True
    assert should_retry_group(mixed) is False
    assert should_retry_group(transient_plus_raw) is False
    assert should_retry_group(only_permanent) is False
