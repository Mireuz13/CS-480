from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol


@dataclass(frozen=True, slots=True)
class TraceEvent:
    """One recorded tool step inside an agent run."""

    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)
    status: Literal["ok", "error"] = "ok"
    observation_key: str = ""


@dataclass(frozen=True, slots=True)
class EvalCase:
    """Golden evaluation example supporting deterministic output, reference grading, and trace checks."""

    case_id: str
    prompt: str
    category: str
    scorer_kind: Literal["exact", "json_subset", "judge"]
    expected_text: str = ""
    expected_json: dict[str, Any] | None = None
    expected_trace: tuple[TraceEvent, ...] | None = None
    rubric: str = ""
    critical: bool = False


@dataclass(frozen=True, slots=True)
class AgentRunArtifact:
    """Output produced by a candidate agent for one EvalCase."""

    case_id: str
    output_text: str
    trace: tuple[TraceEvent, ...] = ()
    latency_ms: float = 0.0
    cost_usd: float = 0.0


@dataclass(frozen=True, slots=True)
class CaseResult:
    """Per-case evaluation verdict and trace diagnostics."""

    case_id: str
    category: str
    critical: bool
    score: float
    passed: bool
    loop_detected: bool
    first_divergent_turn: int | None
    reason: str = ""


@dataclass(frozen=True, slots=True)
class RunSummary:
    """Aggregate report across all EvalCases for one system version."""

    version_name: str
    total_cases: int
    passed_cases: int
    pass_rate: float
    mean_score: float
    slice_pass_rates: dict[str, float]
    critical_failures: list[str]
    loop_failures: list[str]
    total_cost_usd: float
    results_by_id: dict[str, CaseResult]


@dataclass(frozen=True, slots=True)
class PromotionGateVerdict:
    """CI/CD promotion gate verdict comparing baseline vs candidate versions."""

    promoted: bool
    pass_rate_delta: float
    regressed_ids: list[str]
    critical_regressed_ids: list[str]
    blocking_reasons: list[str]


class AgentUnderTest(Protocol):
    """Target agent producing output_text and execution trace for an EvalCase prompt."""

    def execute(self, case: EvalCase) -> AgentRunArtifact:
        """Execute agent on case and capture final text, trace, latency, and cost."""
        ...


class SingleJudgeClient(Protocol):
    """Judge evaluating open-ended outputs using rubric and optional reference answer."""

    def score(self, prompt: str, candidate_text: str, rubric: str, reference: str | None) -> int:
        """Return integer score 1..5."""
        ...


class PairwiseJudgeClient(Protocol):
    """Pairwise judge choosing first, second, or tie."""

    def compare(self, prompt: str, first: str, second: str) -> Literal["first", "second", "tie"]:
        """Compare first vs second response."""
        ...


def compute_cohens_kappa(human_pass: Sequence[bool], judge_pass: Sequence[bool]) -> float:
    """Compute Cohen's kappa handling degenerate uniform predictions cleanly."""
    raise NotImplementedError("Implement Cohen's kappa calibration helper.")


def swap_debias_pair(
    prompt: str,
    answer_a: str,
    answer_b: str,
    judge: PairwiseJudgeClient,
) -> tuple[Literal["A", "B", "tie"], bool]:
    """Compare A vs B in both positions and return (winner, is_consistent)."""
    raise NotImplementedError("Implement pairwise swap position-bias mitigation.")


def detect_trace_issues(
    observed: Sequence[TraceEvent],
    expected: Sequence[TraceEvent] | None,
) -> tuple[bool, int | None]:
    """Return (loop_detected, first_divergent_turn_index)."""
    raise NotImplementedError("Implement trace loop and first-divergence detector.")


class EvalHarness:
    """Orchestrates deterministic + LLM-judge evals, trace diagnostics, and CI regression gates."""

    def __init__(
        self,
        *,
        judge_client: SingleJudgeClient | None = None,
        judge_pass_threshold: int = 4,
    ) -> None:
        self.judge_client = judge_client
        self.judge_pass_threshold = judge_pass_threshold

    def run_version(
        self,
        version_name: str,
        cases: Sequence[EvalCase],
        agent: AgentUnderTest,
    ) -> RunSummary:
        """Execute all cases against agent and aggregate stratified metrics."""
        raise NotImplementedError("Implement eval execution and trace auditing.")

    def check_promotion_gate(
        self,
        baseline: RunSummary,
        candidate: RunSummary,
        *,
        max_pass_rate_drop: float = 0.02,
        max_slice_drop: float = 0.05,
        fail_on_new_loops: bool = True,
    ) -> PromotionGateVerdict:
        """Evaluate CI/CD gate rules comparing candidate against baseline RunSummary."""
        raise NotImplementedError("Implement strict CI promotion gate.")

    def export_report_json(self, summary: RunSummary, output_path: Path) -> None:
        """Persist RunSummary deterministically to disk as JSON."""
        raise NotImplementedError("Implement JSON report serialization.")
