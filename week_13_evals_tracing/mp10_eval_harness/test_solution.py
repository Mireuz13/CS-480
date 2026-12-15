from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_mp10_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
TraceEvent = mod.TraceEvent
EvalCase = mod.EvalCase
AgentRunArtifact = mod.AgentRunArtifact
EvalHarness = mod.EvalHarness
compute_cohens_kappa = mod.compute_cohens_kappa
swap_debias_pair = mod.swap_debias_pair
detect_trace_issues = mod.detect_trace_issues


class ScriptedAgent:
    def __init__(self, outputs: dict[str, AgentRunArtifact]) -> None:
        self._outputs = outputs

    def execute(self, case):
        return self._outputs[case.case_id]


class MockSingleJudge:
    def score(self, prompt: str, candidate_text: str, rubric: str, reference: str | None) -> int:
        if reference and reference.lower() in candidate_text.lower():
            return 5
        return 2


def _golden_cases():
    return [
        EvalCase("c1", "Status code?", "api", "exact", expected_text="200 OK"),
        EvalCase(
            "c2",
            "Extract tax",
            "billing",
            "json_subset",
            expected_json={"tax": 19, "currency": "USD"},
            expected_trace=(TraceEvent("read", {"p": "inv.txt"}), TraceEvent("parse", {})),
            critical=True,
        ),
        EvalCase("c3", "Explain caching", "open", "judge", expected_text="TTL", rubric="Mentions TTL"),
    ]


def test_harness_runs_deterministic_and_judge_cases_cleanly() -> None:
    cases = _golden_cases()
    agent = ScriptedAgent({
        "c1": AgentRunArtifact("c1", "200 ok", cost_usd=0.01),
        "c2": AgentRunArtifact(
            "c2",
            '```json\n{"tax": 19, "currency": "USD"}\n```',
            trace=(TraceEvent("read", {"p": "inv.txt"}), TraceEvent("parse", {})),
            cost_usd=0.02,
        ),
        "c3": AgentRunArtifact("c3", "Caches expire via TTL.", cost_usd=0.01),
    })
    harness = EvalHarness(judge_client=MockSingleJudge(), judge_pass_threshold=4)
    summary = harness.run_version("v1", cases, agent)
    assert summary.total_cases == 3
    assert summary.passed_cases == 3
    assert summary.pass_rate == pytest.approx(1.0)
    assert summary.total_cost_usd == pytest.approx(0.04)
    assert summary.results_by_id["c2"].first_divergent_turn is None


def test_promotion_gate_blocks_critical_regression_and_new_loop() -> None:
    cases = _golden_cases()
    harness = EvalHarness(judge_client=MockSingleJudge())
    base = harness.run_version(
        "v1",
        cases,
        ScriptedAgent({
            "c1": AgentRunArtifact("c1", "200 OK"),
            "c2": AgentRunArtifact("c2", '{"tax": 19, "currency": "USD"}', trace=(TraceEvent("read", {"p": "inv.txt"}), TraceEvent("parse", {}))),
            "c3": AgentRunArtifact("c3", "bad"),
        }),
    )
    cand = harness.run_version(
        "v2",
        cases,
        ScriptedAgent({
            "c1": AgentRunArtifact("c1", "200 OK"),
            "c2": AgentRunArtifact(
                "c2",
                '{"tax": 19, "currency": "EUR"}',
                trace=(TraceEvent("read", {"p": "a"}), TraceEvent("read", {"p": "a"}), TraceEvent("read", {"p": "a"})),
            ),
            "c3": AgentRunArtifact("c3", "Uses TTL cleanly."),
        }),
    )
    gate = harness.check_promotion_gate(base, cand)
    assert gate.promoted is False
    assert gate.critical_regressed_ids == ["c2"]
    assert any("Critical" in r for r in gate.blocking_reasons)
    assert any("loop" in r.lower() for r in gate.blocking_reasons)


def test_promotion_gate_allows_clean_improvement() -> None:
    cases = _golden_cases()
    harness = EvalHarness(judge_client=MockSingleJudge())
    base = harness.run_version(
        "v1",
        cases,
        ScriptedAgent({
            "c1": AgentRunArtifact("c1", "200 OK"),
            "c2": AgentRunArtifact("c2", '{"tax": 19, "currency": "USD"}', trace=(TraceEvent("read", {"p": "inv.txt"}), TraceEvent("parse", {}))),
            "c3": AgentRunArtifact("c3", "vague"),
        }),
    )
    cand = harness.run_version(
        "v2",
        cases,
        ScriptedAgent({
            "c1": AgentRunArtifact("c1", "200 OK"),
            "c2": AgentRunArtifact("c2", '{"tax": 19, "currency": "USD"}', trace=(TraceEvent("read", {"p": "inv.txt"}), TraceEvent("parse", {}))),
            "c3": AgentRunArtifact("c3", "TTL expiration improves latency."),
        }),
    )
    gate = harness.check_promotion_gate(base, cand)
    assert gate.promoted is True
    assert gate.pass_rate_delta > 0


def test_swap_debias_pair_resolves_consistent_and_biased_judges() -> None:
    class BiasedJudge:
        def compare(self, prompt, first, second):
            if "GOLD" in first and "GOLD" not in second:
                return "first"
            if "GOLD" in second and "GOLD" not in first:
                return "second"
            return "first"

    w1, c1 = swap_debias_pair("Q", "ok", "GOLD", BiasedJudge())
    assert (w1, c1) == ("B", True)

    w2, c2 = swap_debias_pair("Q", "plain1", "plain2", BiasedJudge())
    assert (w2, c2) == ("tie", False)


def test_cohens_kappa_calibration() -> None:
    assert compute_cohens_kappa([True, True, False, False], [True, True, False, False]) == pytest.approx(1.0)
    assert compute_cohens_kappa([True] * 8 + [False] * 2, [True] * 10) == pytest.approx(0.0)


def test_trace_detector_catches_periodic_cycle_and_divergence() -> None:
    obs = [
        TraceEvent("search", {"q": "a"}),
        TraceEvent("open", {"id": 1}, "error", "404"),
        TraceEvent("search", {"q": "a"}),
        TraceEvent("open", {"id": 1}, "error", "404"),
    ]
    exp = [TraceEvent("search", {"q": "a"}), TraceEvent("open", {"id": 2})]
    looped, div = detect_trace_issues(obs, exp)
    assert looped is True
    assert div == 1


def test_trace_detector_no_false_positive_on_varied_args() -> None:
    obs = [TraceEvent("read", {"f": "1"}), TraceEvent("read", {"f": "2"}), TraceEvent("read", {"f": "3"})]
    looped, div = detect_trace_issues(obs, obs)
    assert looped is False and div is None


def test_export_report_json_persists_valid_file(tmp_path: Path) -> None:
    cases = [_golden_cases()[0]]
    harness = EvalHarness()
    summary = harness.run_version("v1.2", cases, ScriptedAgent({"c1": AgentRunArtifact("c1", "200 OK")}))
    out_file = tmp_path / "reports" / "eval.json"
    harness.export_report_json(summary, out_file)
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert loaded["version_name"] == "v1.2"
    assert loaded["cases"]["c1"]["passed"] is True


def test_missing_judge_client_for_judge_case_raises() -> None:
    cases = [_golden_cases()[2]]
    harness = EvalHarness(judge_client=None)
    with pytest.raises(RuntimeError):
        harness.run_version("v1", cases, ScriptedAgent({"c3": AgentRunArtifact("c3", "TTL")}))


def test_slice_drop_blocks_promotion_gate() -> None:
    cases = [
        EvalCase("a1", "p1", "auth", "exact", expected_text="ok"),
        EvalCase("a2", "p2", "auth", "exact", expected_text="ok"),
        EvalCase("b1", "p3", "chat", "exact", expected_text="ok"),
    ]
    harness = EvalHarness()
    base = harness.run_version(
        "v1",
        cases,
        ScriptedAgent({"a1": AgentRunArtifact("a1", "ok"), "a2": AgentRunArtifact("a2", "ok"), "b1": AgentRunArtifact("b1", "no")}),
    )
    cand = harness.run_version(
        "v2",
        cases,
        ScriptedAgent({"a1": AgentRunArtifact("a1", "ok"), "a2": AgentRunArtifact("a2", "no"), "b1": AgentRunArtifact("b1", "ok")}),
    )
    gate = harness.check_promotion_gate(base, cand, max_pass_rate_drop=0.1, max_slice_drop=0.1)
    assert gate.promoted is False
    assert any("Slice 'auth'" in r for r in gate.blocking_reasons)


def test_judge_out_of_range_score_raises() -> None:
    class BadJudge:
        def score(self, prompt, candidate_text, rubric, reference):
            return 7

    harness = EvalHarness(judge_client=BadJudge())
    with pytest.raises(ValueError):
        harness.run_version("v1", [_golden_cases()[2]], ScriptedAgent({"c3": AgentRunArtifact("c3", "hi")}))


def test_duplicate_case_ids_rejected() -> None:
    c = _golden_cases()[0]
    with pytest.raises(ValueError):
        EvalHarness().run_version("v1", [c, c], ScriptedAgent({"c1": AgentRunArtifact("c1", "200 OK")}))
