from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_mp08_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
SourceDocument = mod.SourceDocument
SubQuestion = mod.SubQuestion
WorkerResearchOutput = mod.WorkerResearchOutput
ResearchScratchpad = mod.ResearchScratchpad
verify_claim_citations = mod.verify_claim_citations
CitedResearchOrchestrator = mod.CitedResearchOrchestrator


def _doc(doc_id: str, title: str, content: str) -> SourceDocument:
    return SourceDocument(doc_id=doc_id, title=title, content=content, url=f"https://docs.local/{doc_id}")


def test_scratchpad_concurrent_writes_and_dedup() -> None:
    pad = ResearchScratchpad()
    shared = _doc("d1", "Caching Architecture", "Redis cluster handles session storage.")

    def push(i: int) -> None:
        pad.add_worker_output(
            WorkerResearchOutput(f"q{i}", f"Claim {i}", ("d1",), (shared,), tokens_used=100)
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(push, range(18)))

    outputs, docs = pad.snapshot()
    assert len(outputs) == 18
    assert list(docs.keys()) == ["d1"]


def test_citation_gate_rejects_fabricated_uncited_and_offtopic_claims() -> None:
    docs = {"doc_1": _doc("doc_1", "Redis Cache", "Redis serves read-through caches under 2ms.")}
    assert verify_claim_citations("Redis serves read-through caches quickly.", ("doc_1",), docs) == []
    assert len(verify_claim_citations("Uncited assertion.", (), docs)) == 1
    v_missing = verify_claim_citations("Claims something.", ("doc_999",), docs)
    assert len(v_missing) == 1 and "Fabricated" in v_missing[0].reason
    v_off = verify_claim_citations("Quantum gravity bends photons.", ("doc_1",), docs)
    assert len(v_off) == 1


async def test_orchestrator_runs_full_pipeline_cleanly() -> None:
    class Planner:
        def plan(self, topic: str):
            return [
                SubQuestion("q1", "latency", priority=10, estimated_tokens=300),
                SubQuestion("q2", "cost", priority=5, estimated_tokens=300),
            ]

    class Worker:
        async def investigate(self, subq):
            await asyncio.sleep(0.015 if subq.question_id == "q1" else 0.005)
            if subq.question_id == "q1":
                return WorkerResearchOutput(
                    "q1",
                    "Prompt caching cuts prefix latency significantly.",
                    ("d_lat",),
                    (_doc("d_lat", "Prompt Caching", "Prompt caching reduces latency for repeated prefixes."),),
                    tokens_used=250,
                )
            return WorkerResearchOutput(
                "q2",
                "Cascades reduce blended inference spend.",
                ("d_cost",),
                (_doc("d_cost", "Cascade Routing", "Model cascades reduce blended inference spend."),),
                tokens_used=240,
            )

    orch = CitedResearchOrchestrator(Planner(), Worker(), total_token_budget=1000, max_concurrency=2)
    report = await orch.run("LLM optimization")
    assert report.status == "complete"
    assert report.covered_questions == ["q1", "q2"]
    assert report.tokens_spent == 490
    assert report.remaining_budget == 510
    assert len(report.verified_claims) == 2
    assert "[d_lat]" in report.verified_claims[0]
    assert set(report.citations_by_doc_id.keys()) == {"d_lat", "d_cost"}
    assert "## Sources" in report.rendered_markdown


async def test_budget_skip_and_worker_crash_produce_degraded_not_crash() -> None:
    class Planner:
        def plan(self, topic: str):
            return [
                SubQuestion("q_low", "low", priority=1, estimated_tokens=500),
                SubQuestion("q_high", "high", priority=10, estimated_tokens=400),
                SubQuestion("q_boom", "crash", priority=8, estimated_tokens=400),
            ]

    class Worker:
        async def investigate(self, subq):
            if subq.question_id == "q_boom":
                raise RuntimeError("Upstream 503")
            return WorkerResearchOutput(
                subq.question_id,
                "High priority finding on sandboxing.",
                ("d_sb",),
                (_doc("d_sb", "Sandboxing", "Sandboxing isolates untrusted execution tools."),),
                tokens_used=400,
            )

    # Budget 800 fits q_high (400) + q_boom (400); once q_high spends 400 only 400 remains, skipping q_low (500)!
    orch = CitedResearchOrchestrator(Planner(), Worker(), total_token_budget=800, max_concurrency=3)
    report = await orch.run("Security")
    assert report.status == "degraded"
    assert report.covered_questions == ["q_high"]
    assert "q_boom" in report.failed_questions
    assert report.skipped_for_budget == ["q_low"]
    assert len(report.verified_claims) == 1


async def test_synthesizer_fabricated_citation_rejected_by_gate() -> None:
    class Planner:
        def plan(self, topic: str):
            return [SubQuestion("q1", "topic", priority=5, estimated_tokens=200)]

    class Worker:
        async def investigate(self, subq):
            return WorkerResearchOutput(
                "q1",
                "Real finding about batching.",
                ("doc_real",),
                (_doc("doc_real", "Batching", "Batching reduces overhead per model call."),),
                tokens_used=150,
            )

    class HallucinatingSynthesizer:
        def draft_claims(self, topic: str, findings):
            return [
                ("Batching cuts model call overhead.", ("doc_real",)),
                ("Unverified claim citing phantom paper.", ("doc_phantom_99",)),
            ]

    orch = CitedResearchOrchestrator(Planner(), Worker(), HallucinatingSynthesizer())
    report = await orch.run("Batching")
    assert report.status == "degraded"
    assert len(report.verified_claims) == 1
    assert len(report.rejected_claims) == 1
    assert report.rejected_claims[0].doc_id == "doc_phantom_99"


async def test_all_workers_timeout_marks_failed() -> None:
    class Planner:
        def plan(self, topic: str):
            return [SubQuestion("q1", "slow", priority=1, estimated_tokens=100)]

    class SlowWorker:
        async def investigate(self, subq):
            await asyncio.sleep(0.2)
            return WorkerResearchOutput("q1", "late", (), (), tokens_used=100)

    orch = CitedResearchOrchestrator(Planner(), SlowWorker(), per_worker_timeout=0.02)
    report = await orch.run("Timeout")
    assert report.status == "failed"
    assert "q1" in report.failed_questions


def test_concurrency_cap_respected() -> None:
    active = 0
    max_active = 0

    class Planner:
        def plan(self, topic: str):
            return [SubQuestion(f"q{i}", "x", priority=i, estimated_tokens=100) for i in range(6)]

    class Worker:
        async def investigate(self, subq):
            nonlocal active, max_active
            active += 1
            max_active = max(max_active, active)
            await asyncio.sleep(0.01)
            active -= 1
            return WorkerResearchOutput(
                subq.question_id,
                f"Worker finding for topic concurrency {subq.question_id}.",
                ("d_shared",),
                (_doc("d_shared", "Concurrency", "Worker finding describes bounded topic concurrency."),),
                tokens_used=50,
            )

    orch = CitedResearchOrchestrator(Planner(), Worker(), total_token_budget=2000, max_concurrency=2)
    report = asyncio.run(orch.run("Concurrency"))
    assert max_active <= 2
    assert len(report.covered_questions) == 6


def test_orchestrator_validation_errors() -> None:
    class DummyP:
        def plan(self, t):
            return []

    class DummyW:
        async def investigate(self, q):
            raise RuntimeError("unused")

    with pytest.raises(ValueError):
        CitedResearchOrchestrator(DummyP(), DummyW(), total_token_budget=-1)
    with pytest.raises(ValueError):
        CitedResearchOrchestrator(DummyP(), DummyW(), max_concurrency=0)
    with pytest.raises(ValueError):
        CitedResearchOrchestrator(DummyP(), DummyW(), per_worker_timeout=0.0)


async def test_duplicate_claims_across_workers_merge_citations() -> None:
    class Planner:
        def plan(self, topic: str):
            return [
                SubQuestion("q1", "first", priority=10, estimated_tokens=150),
                SubQuestion("q2", "second", priority=5, estimated_tokens=150),
            ]

    class Worker:
        async def investigate(self, subq):
            if subq.question_id == "q1":
                return WorkerResearchOutput(
                    "q1",
                    "Prompt caching reduces input latency.",
                    ("d1",),
                    (_doc("d1", "Caching Guide", "Prompt caching reduces input latency substantially."),),
                    tokens_used=100,
                )
            return WorkerResearchOutput(
                "q2",
                "  prompt   caching reduces input latency. ",
                ("d2",),
                (_doc("d2", "Latency Benchmarks", "Benchmarks confirm prompt caching reduces input latency."),),
                tokens_used=100,
            )

    report = await CitedResearchOrchestrator(Planner(), Worker()).run("Caching")
    assert report.status == "complete"
    assert len(report.verified_claims) == 1
    assert "[d1]" in report.verified_claims[0] and "[d2]" in report.verified_claims[0]


async def test_empty_plan_completes_cleanly() -> None:
    class EmptyPlanner:
        def plan(self, topic: str):
            return []

    class UnusedWorker:
        async def investigate(self, subq):
            raise AssertionError("Should not run")

    report = await CitedResearchOrchestrator(EmptyPlanner(), UnusedWorker(), total_token_budget=500).run("Empty")
    assert report.status == "complete"
    assert report.verified_claims == []
    assert report.tokens_spent == 0
    assert report.remaining_budget == 500


async def test_zero_budget_skips_all_nonzero_subquestions() -> None:
    class Planner:
        def plan(self, topic: str):
            return [SubQuestion("q1", "costly", priority=5, estimated_tokens=100)]

    class Worker:
        async def investigate(self, subq):
            raise AssertionError("Budget 0 must skip")

    report = await CitedResearchOrchestrator(Planner(), Worker(), total_token_budget=0).run("Tight budget")
    assert report.status == "degraded"
    assert report.skipped_for_budget == ["q1"]
    assert report.remaining_budget == 0


def test_verify_claim_citations_allows_multi_doc_and_custom_overlap() -> None:
    docs = {
        "a": _doc("a", "Sandboxing", "Container sandboxing isolates tools safely."),
        "b": _doc("b", "Tokens", "Output limits bound generation spend."),
    }
    assert verify_claim_citations("Sandboxing isolates tools and limits spend.", ("a", "b"), docs, min_keyword_overlap=2) == []
    assert len(verify_claim_citations("Random unrelated claim here.", ("a",), docs, min_keyword_overlap=1)) == 1


def test_scratchpad_snapshot_returns_isolated_copies() -> None:
    pad = ResearchScratchpad()
    pad.add_worker_output(
        WorkerResearchOutput("q1", "Fact", ("d1",), (_doc("d1", "T", "Body fact text."),), tokens_used=50)
    )
    outs, docs = pad.snapshot()
    outs.clear()
    docs.clear()
    outs2, docs2 = pad.snapshot()
    assert len(outs2) == 1 and "d1" in docs2
