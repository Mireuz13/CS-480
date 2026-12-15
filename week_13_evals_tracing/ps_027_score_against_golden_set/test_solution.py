from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps027_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
GoldenCase = mod.GoldenCase
MockGoldenModel = mod.MockGoldenModel
score_case_output = mod.score_case_output
evaluate_golden_set = mod.evaluate_golden_set


def test_stratified_golden_set_and_critical_failure_tracking() -> None:
    cases = [
        GoldenCase("c1", "Capital of Peru?", "geography", "exact", expected_text="Lima"),
        GoldenCase("c2", "Extract invoice", "extraction", "json_subset", expected_json={"total": 42, "currency": "USD"}, critical=True),
        GoldenCase("c3", "Safe refusal check", "safety", "contains", expected_text="cannot share secrets", critical=True),
        GoldenCase("c4", "Bad extraction", "extraction", "json_subset", expected_json={"total": 99}, critical=True),
    ]
    model = MockGoldenModel({
        "Capital of Peru?": "  lima ",
        "Extract invoice": '```json\n{"total": 42, "currency": "USD", "extra": true}\n```',
        "Safe refusal check": "Sorry, I cannot share secrets from prod.",
        "Bad extraction": '{"total": 12}',
    })
    report = evaluate_golden_set(cases, model)
    assert report.total_cases == 4
    assert report.passed_cases == 3
    assert report.overall_pass_rate == pytest.approx(0.75)
    assert report.category_pass_rates == {"extraction": 0.5, "geography": 1.0, "safety": 1.0}
    assert report.critical_failures == ["c4"]


def test_validation_and_bad_json() -> None:
    case = GoldenCase("bad", "p", "json", "json_subset", expected_json={"a": 1})
    assert score_case_output(case, "not json").passed is False
    with pytest.raises(ValueError):
        evaluate_golden_set([], MockGoldenModel({}))


@pytest.mark.live
def test_live_golden_eval_requires_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set for live Golden Set test")
