from __future__ import annotations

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


def score_case_output(case: GoldenCase, output: str) -> CaseEvaluation:
    """Score one model completion against a GoldenCase specification."""
    raise NotImplementedError("Implement exact, contains, and json_subset scoring modes.")


def evaluate_golden_set(
    cases: Sequence[GoldenCase],
    model: GoldenModelClient,
) -> GoldenSetReport:
    """Run all GoldenCases against model and compute stratified pass rates."""
    raise NotImplementedError("Implement Golden Set runner and per-category reporting.")
