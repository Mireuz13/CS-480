from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

ScorerFn = Callable[[str, float, str], bool]

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", flags=re.DOTALL | re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ScorerTestCase:
    """One adversarial behavioral test assertion for the invoice extraction scorer."""

    name: str
    raw_output: str
    expected_total: float
    expected_currency: str
    expected_passed: bool


@dataclass(frozen=True, slots=True)
class MutationReport:
    """Results of executing a test suite against the healthy implementation and all mutants."""

    healthy_passed: bool
    healthy_failures: list[str]
    killed_mutants: list[str]
    survived_mutants: list[str]


def score_invoice_extraction(
    raw_output: str,
    expected_total: float,
    expected_currency: str,
) -> bool:
    """Healthy reference scorer: parses JSON (optional fenced), verifies currency & total within 0.01."""
    text = raw_output.strip()
    m = _FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return False
    if not isinstance(data, dict):
        return False
    total = data.get("total")
    currency = data.get("currency")
    if isinstance(total, bool) or not isinstance(total, (int, float)) or not math.isfinite(float(total)):
        return False
    if not isinstance(currency, str):
        return False
    return currency.strip().upper() == expected_currency.strip().upper() and abs(float(total) - expected_total) <= 0.01


def _mutant_ignores_currency(raw_output: str, expected_total: float, expected_currency: str) -> bool:
    text = _FENCE_RE.sub(r"\1", raw_output.strip())
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and abs(float(data.get("total", -999)) - expected_total) <= 0.01


def _mutant_swallows_bad_json_as_true(raw_output: str, expected_total: float, expected_currency: str) -> bool:
    if raw_output.strip().startswith("{") and "}" not in raw_output:
        return True
    try:
        return score_invoice_extraction(raw_output, expected_total, expected_currency)
    except Exception:
        return True


def _mutant_loose_tolerance(raw_output: str, expected_total: float, expected_currency: str) -> bool:
    text = raw_output.strip()
    m = _FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return False
    if not isinstance(data, dict) or not isinstance(data.get("currency"), str):
        return False
    return (
        data["currency"].strip().upper() == expected_currency.strip().upper()
        and abs(float(data.get("total", -999)) - expected_total) <= 1.0
    )


def _mutant_no_markdown_fence(raw_output: str, expected_total: float, expected_currency: str) -> bool:
    try:
        data = json.loads(raw_output.strip())
    except json.JSONDecodeError:
        return False
    if not isinstance(data, dict) or not isinstance(data.get("currency"), str):
        return False
    return (
        data["currency"].strip().upper() == expected_currency.strip().upper()
        and abs(float(data.get("total", -999)) - expected_total) <= 0.01
    )


def _mutant_case_sensitive_currency(raw_output: str, expected_total: float, expected_currency: str) -> bool:
    try:
        data = json.loads(_FENCE_RE.sub(r"\1", raw_output.strip()))
    except json.JSONDecodeError:
        return False
    if not isinstance(data, dict):
        return False
    return data.get("currency") == expected_currency and abs(float(data.get("total", -999)) - expected_total) <= 0.01


BUGGY_MUTANTS: dict[str, ScorerFn] = {
    "ignores_currency": _mutant_ignores_currency,
    "swallows_truncated_json": _mutant_swallows_bad_json_as_true,
    "loose_rounding_tolerance": _mutant_loose_tolerance,
    "breaks_on_markdown_fence": _mutant_no_markdown_fence,
    "case_sensitive_currency": _mutant_case_sensitive_currency,
}


def evaluate_mutation_suite(
    cases: Sequence[ScorerTestCase],
    healthy_fn: ScorerFn,
    mutants: Mapping[str, ScorerFn],
) -> MutationReport:
    """Verify cases pass on healthy_fn and kill every mutant in mutants."""
    healthy_failures: list[str] = []
    for tc in cases:
        got = healthy_fn(tc.raw_output, tc.expected_total, tc.expected_currency)
        if got != tc.expected_passed:
            healthy_failures.append(tc.name)

    killed: list[str] = []
    survived: list[str] = []
    for name, fn in sorted(mutants.items()):
        caught = False
        for tc in cases:
            try:
                got = fn(tc.raw_output, tc.expected_total, tc.expected_currency)
            except Exception:
                caught = True
                break
            if got != tc.expected_passed:
                caught = True
                break
        if caught:
            killed.append(name)
        else:
            survived.append(name)

    return MutationReport(
        healthy_passed=len(healthy_failures) == 0 and len(cases) > 0,
        healthy_failures=healthy_failures,
        killed_mutants=killed,
        survived_mutants=survived,
    )


def build_eval_test_cases() -> list[ScorerTestCase]:
    """Comprehensive behavioral suite passing healthy scorer while killing all mutants."""
    return [
        ScorerTestCase(
            name="exact_clean_json",
            raw_output='{"total": 100.0, "currency": "USD"}',
            expected_total=100.0,
            expected_currency="USD",
            expected_passed=True,
        ),
        ScorerTestCase(
            name="fenced_json_block_valid",
            raw_output='```json\n{"total": 250.50, "currency": "USD"}\n```',
            expected_total=250.50,
            expected_currency="USD",
            expected_passed=True,
        ),
        ScorerTestCase(
            name="case_insensitive_currency_valid",
            raw_output='{"total": 42.0, "currency": " usd "}',
            expected_total=42.0,
            expected_currency="USD",
            expected_passed=True,
        ),
        ScorerTestCase(
            name="wrong_currency_rejected",
            raw_output='{"total": 100.0, "currency": "EUR"}',
            expected_total=100.0,
            expected_currency="USD",
            expected_passed=False,
        ),
        ScorerTestCase(
            name="truncated_invalid_json_rejected",
            raw_output='{"total": 100.0, "currency": "USD"',
            expected_total=100.0,
            expected_currency="USD",
            expected_passed=False,
        ),
        ScorerTestCase(
            name="excessive_rounding_drift_rejected",
            raw_output='{"total": 100.50, "currency": "USD"}',
            expected_total=100.0,
            expected_currency="USD",
            expected_passed=False,
        ),
    ]
