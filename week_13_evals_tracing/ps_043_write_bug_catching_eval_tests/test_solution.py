from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps043_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
BUGGY_MUTANTS = mod.BUGGY_MUTANTS
score_invoice_extraction = mod.score_invoice_extraction
evaluate_mutation_suite = mod.evaluate_mutation_suite
build_eval_test_cases = mod.build_eval_test_cases


def test_student_suite_passes_healthy_with_zero_false_positives() -> None:
    cases = build_eval_test_cases()
    report = evaluate_mutation_suite(cases, score_invoice_extraction, {})
    assert report.healthy_passed is True
    assert report.healthy_failures == []


def test_student_suite_kills_every_silent_bug_mutant() -> None:
    cases = build_eval_test_cases()
    report = evaluate_mutation_suite(cases, score_invoice_extraction, BUGGY_MUTANTS)
    assert report.healthy_passed is True
    assert report.survived_mutants == [], f"Mutants escaped your tests: {report.survived_mutants}"
    assert set(report.killed_mutants) == set(BUGGY_MUTANTS.keys())
