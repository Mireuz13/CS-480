from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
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
    if not human_pass or len(human_pass) != len(judge_pass):
        raise ValueError("Paired sequences must be non-empty and identical length")
    n = len(human_pass)
    p_o = sum(1 for h, j in zip(human_pass, judge_pass, strict=True) if h == j) / n
    hc = Counter(human_pass)
    jc = Counter(judge_pass)
    p_e = sum((hc[c] / n) * (jc[c] / n) for c in (True, False))
    if math.isclose(1.0 - p_e, 0.0, abs_tol=1e-12):
        return 1.0 if math.isclose(p_o, 1.0, abs_tol=1e-12) else 0.0
    return (p_o - p_e) / (1.0 - p_e)


def swap_debias_pair(
    prompt: str,
    answer_a: str,
    answer_b: str,
    judge: PairwiseJudgeClient,
) -> tuple[Literal["A", "B", "tie"], bool]:
    """Compare A vs B in both positions and return (winner, is_consistent)."""
    c1 = judge.compare(prompt, answer_a, answer_b)
    c2 = judge.compare(prompt, answer_b, answer_a)
    m1: Literal["A", "B", "tie"] = "A" if c1 == "first" else ("B" if c1 == "second" else "tie")
    m2: Literal["A", "B", "tie"] = "B" if c2 == "first" else ("A" if c2 == "second" else "tie")
    if m1 == m2:
        return (m1, True)
    return ("tie", False)


def _sig(ev: TraceEvent) -> tuple[str, str, str, str]:
    return (ev.tool_name, json.dumps(ev.args, sort_keys=True), ev.status, ev.observation_key.strip())


def detect_trace_issues(
    observed: Sequence[TraceEvent],
    expected: Sequence[TraceEvent] | None,
) -> tuple[bool, int | None]:
    """Return (loop_detected, first_divergent_turn_index)."""
    loop_detected = False
    sigs = [_sig(e) for e in observed]
    if len(sigs) >= 3 and len(set(sigs[-3:])) == 1:
        loop_detected = True
    elif len(sigs) >= 4 and sigs[-4:-2] == sigs[-2:] and len(set(sigs[-2:])) > 1:
        loop_detected = True

    first_div: int | None = None
    if expected is not None:
        shared = min(len(observed), len(expected))
        for i in range(shared):
            if (
                observed[i].tool_name != expected[i].tool_name
                or observed[i].args != expected[i].args
                or observed[i].status != expected[i].status
            ):
                first_div = i
                break
        if first_div is None and len(observed) != len(expected):
            first_div = shared

    return (loop_detected, first_div)


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", flags=re.DOTALL | re.IGNORECASE)


class EvalHarness:
    """Orchestrates deterministic + LLM-judge evals, trace diagnostics, and CI regression gates."""

    def __init__(
        self,
        *,
        judge_client: SingleJudgeClient | None = None,
        judge_pass_threshold: int = 4,
    ) -> None:
        if not (1 <= judge_pass_threshold <= 5):
            raise ValueError("judge_pass_threshold must be 1..5")
        self.judge_client = judge_client
        self.judge_pass_threshold = judge_pass_threshold

    def _score_single(self, case: EvalCase, art: AgentRunArtifact) -> CaseResult:
        loop_detected, div_turn = detect_trace_issues(art.trace, case.expected_trace)
        passed = False
        score = 0.0
        reason = ""

        if case.scorer_kind == "exact":
            passed = art.output_text.strip().lower() == case.expected_text.strip().lower()
            score = 1.0 if passed else 0.0
            if not passed:
                reason = f"Exact mismatch: expected {case.expected_text!r}, got {art.output_text!r}"
        elif case.scorer_kind == "json_subset":
            raw = art.output_text.strip()
            m = _FENCE_RE.search(raw)
            if m:
                raw = m.group(1).strip()
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = None
            exp = case.expected_json or {}
            if not isinstance(parsed, dict):
                reason = "Invalid JSON object"
            else:
                bad = [k for k, v in exp.items() if parsed.get(k) != v]
                passed = len(bad) == 0
                score = 1.0 if passed else 0.0
                if not passed:
                    reason = f"JSON key mismatch: {', '.join(bad)}"
        elif case.scorer_kind == "judge":
            if self.judge_client is None:
                raise RuntimeError(f"Case {case.case_id!r} requires judge_client")
            raw_score = int(
                self.judge_client.score(
                    case.prompt,
                    art.output_text,
                    case.rubric,
                    case.expected_text or None,
                )
            )
            if not (1 <= raw_score <= 5):
                raise ValueError(f"Judge returned out-of-range score: {raw_score}")
            score = (raw_score - 1) / 4.0
            passed = raw_score >= self.judge_pass_threshold
            if not passed:
                reason = f"Judge score {raw_score} < threshold {self.judge_pass_threshold}"
        else:
            raise ValueError(f"Unknown scorer_kind: {case.scorer_kind!r}")

        if loop_detected:
            passed = False
            reason = f"{reason}; agent stuck in loop".strip("; ")

        return CaseResult(
            case_id=case.case_id,
            category=case.category,
            critical=case.critical,
            score=score,
            passed=passed,
            loop_detected=loop_detected,
            first_divergent_turn=div_turn,
            reason=reason,
        )

    def run_version(
        self,
        version_name: str,
        cases: Sequence[EvalCase],
        agent: AgentUnderTest,
    ) -> RunSummary:
        """Execute all cases against agent and aggregate stratified metrics."""
        if not cases:
            raise ValueError("cases must not be empty")
        results_by_id: dict[str, CaseResult] = {}
        by_cat_total: dict[str, int] = defaultdict(int)
        by_cat_pass: dict[str, int] = defaultdict(int)
        critical_failures: list[str] = []
        loop_failures: list[str] = []
        total_cost = 0.0

        for case in cases:
            if case.case_id in results_by_id:
                raise ValueError(f"Duplicate case_id {case.case_id!r}")
            art = agent.execute(case)
            total_cost += art.cost_usd
            res = self._score_single(case, art)
            results_by_id[case.case_id] = res
            by_cat_total[case.category] += 1
            if res.passed:
                by_cat_pass[case.category] += 1
            elif res.critical:
                critical_failures.append(case.case_id)
            if res.loop_detected:
                loop_failures.append(case.case_id)

        n = len(results_by_id)
        passed_cnt = sum(1 for r in results_by_id.values() if r.passed)
        mean_score = sum(r.score for r in results_by_id.values()) / n
        slice_rates = {c: by_cat_pass[c] / by_cat_total[c] for c in sorted(by_cat_total)}
        return RunSummary(
            version_name=version_name,
            total_cases=n,
            passed_cases=passed_cnt,
            pass_rate=passed_cnt / n,
            mean_score=mean_score,
            slice_pass_rates=slice_rates,
            critical_failures=critical_failures,
            loop_failures=loop_failures,
            total_cost_usd=total_cost,
            results_by_id=results_by_id,
        )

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
        if set(baseline.results_by_id) != set(candidate.results_by_id):
            raise ValueError("baseline and candidate must evaluate identical case_ids")

        regressed: list[str] = []
        critical_regressed: list[str] = []
        for cid in sorted(baseline.results_by_id):
            b = baseline.results_by_id[cid]
            c = candidate.results_by_id[cid]
            if b.passed and not c.passed:
                regressed.append(cid)
                if b.critical or c.critical:
                    critical_regressed.append(cid)

        reasons: list[str] = []
        delta = candidate.pass_rate - baseline.pass_rate
        if delta < -max_pass_rate_drop - 1e-12:
            reasons.append(f"Overall pass_rate dropped by {-delta:.3f} (limit {max_pass_rate_drop:.3f})")

        for cat, base_r in sorted(baseline.slice_pass_rates.items()):
            cand_r = candidate.slice_pass_rates.get(cat, 0.0)
            if cand_r - base_r < -max_slice_drop - 1e-12:
                reasons.append(f"Slice {cat!r} dropped from {base_r:.3f} to {cand_r:.3f}")

        if critical_regressed:
            reasons.append(f"Critical regression(s): {', '.join(critical_regressed)}")

        if fail_on_new_loops:
            new_loops = sorted(set(candidate.loop_failures) - set(baseline.loop_failures))
            if new_loops:
                reasons.append(f"New agent loop(s) detected: {', '.join(new_loops)}")

        return PromotionGateVerdict(
            promoted=len(reasons) == 0,
            pass_rate_delta=delta,
            regressed_ids=regressed,
            critical_regressed_ids=critical_regressed,
            blocking_reasons=reasons,
        )

    def export_report_json(self, summary: RunSummary, output_path: Path) -> None:
        """Persist RunSummary deterministically to disk as JSON."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version_name": summary.version_name,
            "total_cases": summary.total_cases,
            "passed_cases": summary.passed_cases,
            "pass_rate": summary.pass_rate,
            "mean_score": summary.mean_score,
            "slice_pass_rates": summary.slice_pass_rates,
            "critical_failures": summary.critical_failures,
            "loop_failures": summary.loop_failures,
            "total_cost_usd": summary.total_cost_usd,
            "cases": {
                cid: {
                    "category": r.category,
                    "critical": r.critical,
                    "score": r.score,
                    "passed": r.passed,
                    "loop_detected": r.loop_detected,
                    "first_divergent_turn": r.first_divergent_turn,
                    "reason": r.reason,
                }
                for cid, r in sorted(summary.results_by_id.items())
            },
        }
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
