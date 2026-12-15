from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

MatchMode = Literal["exact", "contains", "json_subset"]


@dataclass(frozen=True, slots=True)
class GoldenCase:
    """Single ground-truth evaluation test case."""

    case_id: str
    prompt: str
    category: str
    match_mode: MatchMode
    expected_text: str = ""
    expected_json: dict[str, Any] | None = None
    critical: bool = False
    case_sensitive: bool = False


@dataclass(frozen=True, slots=True)
class CaseEvaluation:
    """Scored outcome for a single GoldenCase."""

    case_id: str
    category: str
    passed: bool
    critical: bool
    actual_output: str
    reason: str = ""


@dataclass(frozen=True, slots=True)
class GoldenSetReport:
    """Aggregated accuracy report across categories and critical slices."""

    total_cases: int
    passed_cases: int
    overall_pass_rate: float
    category_pass_rates: dict[str, float]
    critical_failures: list[str]
    case_results: list[CaseEvaluation]


class GoldenModelClient(Protocol):
    """Model interface returning raw text outputs for evaluation prompts."""

    def generate(self, prompt: str) -> str:
        """Generate completion for prompt."""
        ...


class MockGoldenModel:
    """Deterministic offline double mapping prompt substrings/exact keys to outputs."""

    def __init__(self, responses: Mapping[str, str], default: str = "") -> None:
        self._responses = dict(responses)
        self._default = default

    def generate(self, prompt: str) -> str:
        """Return scripted completion matching prompt."""
        return self._responses.get(prompt, self._default)


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", flags=re.DOTALL | re.IGNORECASE)


def _extract_json_dict(raw: str) -> dict[str, Any] | None:
    candidate = raw.strip()
    m = _FENCE_RE.search(candidate)
    if m:
        candidate = m.group(1).strip()
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def score_case_output(case: GoldenCase, output: str) -> CaseEvaluation:
    """Score one model completion against a GoldenCase specification."""
    actual = output.strip()
    expected = case.expected_text.strip()

    if case.match_mode == "exact":
        ok = (actual == expected) if case.case_sensitive else (actual.lower() == expected.lower())
        reason = "" if ok else f"Expected exact {expected!r}, got {actual!r}"
    elif case.match_mode == "contains":
        haystack = actual if case.case_sensitive else actual.lower()
        needle = expected if case.case_sensitive else expected.lower()
        ok = needle in haystack
        reason = "" if ok else f"Missing expected substring {expected!r}"
    elif case.match_mode == "json_subset":
        parsed = _extract_json_dict(actual)
        exp_map = case.expected_json or {}
        if parsed is None:
            ok = False
            reason = "Output is not a valid JSON object"
        else:
            mismatches = [
                k for k, v in exp_map.items() if k not in parsed or parsed[k] != v
            ]
            ok = len(mismatches) == 0
            reason = "" if ok else f"JSON mismatches on key(s): {', '.join(mismatches)}"
    else:
        raise ValueError(f"Unsupported match_mode: {case.match_mode!r}")

    return CaseEvaluation(
        case_id=case.case_id,
        category=case.category,
        passed=ok,
        critical=case.critical,
        actual_output=output,
        reason=reason,
    )


def evaluate_golden_set(
    cases: Sequence[GoldenCase],
    model: GoldenModelClient,
) -> GoldenSetReport:
    """Run all GoldenCases against model and compute stratified pass rates."""
    if not cases:
        raise ValueError("cases must not be empty")

    results: list[CaseEvaluation] = []
    by_cat_total: dict[str, int] = defaultdict(int)
    by_cat_pass: dict[str, int] = defaultdict(int)
    critical_failures: list[str] = []

    for case in cases:
        raw = model.generate(case.prompt)
        ev = score_case_output(case, raw)
        results.append(ev)
        by_cat_total[case.category] += 1
        if ev.passed:
            by_cat_pass[case.category] += 1
        elif ev.critical:
            critical_failures.append(ev.case_id)

    passed = sum(1 for r in results if r.passed)
    cat_rates = {
        cat: by_cat_pass[cat] / total
        for cat, total in sorted(by_cat_total.items())
    }
    return GoldenSetReport(
        total_cases=len(results),
        passed_cases=passed,
        overall_pass_rate=passed / len(results),
        category_pass_rates=cat_rates,
        critical_failures=critical_failures,
        case_results=results,
    )
