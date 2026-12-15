from __future__ import annotations

import asyncio
import re
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class SourceDocument:
    """Retrieved reference artifact registered in the shared scratchpad."""

    doc_id: str
    title: str
    content: str
    url: str = ""


@dataclass(frozen=True, slots=True)
class SubQuestion:
    """Prioritized research question dispatched to a worker subagent."""

    question_id: str
    query: str
    priority: int
    estimated_tokens: int


@dataclass(frozen=True, slots=True)
class WorkerResearchOutput:
    """Structured findings and source docs returned by one research worker."""

    question_id: str
    claim: str
    cited_doc_ids: tuple[str, ...]
    documents: tuple[SourceDocument, ...]
    tokens_used: int
    confidence: float = 0.8


@dataclass(frozen=True, slots=True)
class CitationViolation:
    """Detected unsupported or fabricated citation."""

    claim: str
    doc_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class ResearchReport:
    """Final multi-agent report with grounded citations and budget telemetry."""

    status: Literal["complete", "degraded", "failed"]
    topic: str
    verified_claims: list[str]
    rejected_claims: list[CitationViolation]
    citations_by_doc_id: dict[str, SourceDocument]
    covered_questions: list[str]
    skipped_for_budget: list[str]
    failed_questions: dict[str, str]
    tokens_spent: int
    remaining_budget: int
    rendered_markdown: str = ""


class ResearchWorker(Protocol):
    """Async subagent worker answering one prioritized subquestion."""

    async def investigate(self, subq: SubQuestion) -> WorkerResearchOutput:
        """Run research for one subquestion."""
        ...


class QueryPlanner(Protocol):
    """Decomposes a topic into prioritized SubQuestions."""

    def plan(self, topic: str) -> list[SubQuestion]:
        """Return candidate subquestions for topic."""
        ...


class ResearchSynthesizer(Protocol):
    """Produces draft claims from collected scratchpad findings."""

    def draft_claims(self, topic: str, findings: Sequence[WorkerResearchOutput]) -> list[tuple[str, tuple[str, ...]]]:
        """Return list of (claim_sentence, cited_doc_ids) tuples."""
        ...


class ResearchScratchpad:
    """Concurrency-safe repository for collected findings and retrieved documents."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._outputs: list[WorkerResearchOutput] = []
        self._docs: dict[str, SourceDocument] = {}

    def add_worker_output(self, output: WorkerResearchOutput) -> None:
        """Safely record worker output and deduplicate source documents by doc_id."""
        with self._lock:
            self._outputs.append(output)
            for doc in output.documents:
                if doc.doc_id not in self._docs:
                    self._docs[doc.doc_id] = doc

    def snapshot(self) -> tuple[list[WorkerResearchOutput], dict[str, SourceDocument]]:
        """Return immutable snapshots of findings and registered documents."""
        with self._lock:
            return (list(self._outputs), dict(self._docs))


_TOKEN_RE = re.compile(r"[a-z0-9]{4,}")
_STOPWORDS = {"that", "this", "with", "from", "have", "were", "their", "about", "which", "when", "what"}


def _content_terms(text: str) -> set[str]:
    return {w for w in _TOKEN_RE.findall(text.lower()) if w not in _STOPWORDS}


def verify_claim_citations(
    claim: str,
    cited_doc_ids: Sequence[str],
    docs_by_id: dict[str, SourceDocument],
    *,
    min_keyword_overlap: int = 1,
) -> list[CitationViolation]:
    """Validate that cited_doc_ids are non-empty, registered, and topically aligned with claim."""
    if not cited_doc_ids:
        return [CitationViolation(claim=claim, doc_id="", reason="Uncited claim has zero sources")]

    claim_terms = _content_terms(claim)
    violations: list[CitationViolation] = []
    for doc_id in cited_doc_ids:
        doc = docs_by_id.get(doc_id)
        if doc is None:
            violations.append(
                CitationViolation(
                    claim=claim,
                    doc_id=doc_id,
                    reason=f"Fabricated or missing citation [{doc_id}]",
                )
            )
            continue
        doc_terms = _content_terms(f"{doc.title} {doc.content}")
        if min_keyword_overlap > 0 and claim_terms and len(claim_terms & doc_terms) < min_keyword_overlap:
            violations.append(
                CitationViolation(
                    claim=claim,
                    doc_id=doc_id,
                    reason=f"Source [{doc_id}] has insufficient topical grounding for claim",
                )
            )
    return violations


class _DefaultSynthesizer:
    def draft_claims(
        self, topic: str, findings: Sequence[WorkerResearchOutput]
    ) -> list[tuple[str, tuple[str, ...]]]:
        seen: dict[str, tuple[str, tuple[str, ...]]] = {}
        for item in findings:
            norm = " ".join(item.claim.strip().lower().split())
            if not norm:
                continue
            if norm not in seen:
                seen[norm] = (item.claim.strip(), tuple(dict.fromkeys(item.cited_doc_ids)))
            else:
                prev_claim, prev_cites = seen[norm]
                seen[norm] = (prev_claim, tuple(dict.fromkeys([*prev_cites, *item.cited_doc_ids])))
        return list(seen.values())


class CitedResearchOrchestrator:
    """Budgeted, fault-isolated multi-agent research pipeline with verified citations."""

    def __init__(
        self,
        planner: QueryPlanner,
        worker: ResearchWorker,
        synthesizer: ResearchSynthesizer | None = None,
        *,
        total_token_budget: int = 2000,
        max_concurrency: int = 3,
        per_worker_timeout: float = 0.25,
    ) -> None:
        if total_token_budget < 0:
            raise ValueError("total_token_budget must be non-negative")
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be at least 1")
        if per_worker_timeout <= 0.0:
            raise ValueError("per_worker_timeout must be positive")
        self.planner = planner
        self.worker = worker
        self.synthesizer = synthesizer or _DefaultSynthesizer()
        self.total_token_budget = total_token_budget
        self.max_concurrency = max_concurrency
        self.per_worker_timeout = per_worker_timeout

    async def run(self, topic: str) -> ResearchReport:
        """Plan, budget-execute workers, merge findings, verify citations, and render report."""
        planned = self.planner.plan(topic)
        ordered = sorted(enumerate(planned), key=lambda p: (-p[1].priority, p[0]))
        rank_map = {q.question_id: r for r, (_, q) in enumerate(ordered)}

        scratchpad = ResearchScratchpad()
        lock = asyncio.Lock()
        sem = asyncio.Semaphore(self.max_concurrency)
        spent = 0
        reserved = 0
        covered: list[str] = []
        skipped: list[str] = []
        failed: dict[str, str] = {}

        async def _dispatch(subq: SubQuestion) -> None:
            nonlocal spent, reserved
            async with sem:
                async with lock:
                    if spent + reserved + subq.estimated_tokens > self.total_token_budget:
                        skipped.append(subq.question_id)
                        return
                    reserved += subq.estimated_tokens
                try:
                    out = await asyncio.wait_for(
                        self.worker.investigate(subq),
                        timeout=self.per_worker_timeout,
                    )
                    actual = max(0, out.tokens_used)
                except asyncio.CancelledError:
                    async with lock:
                        reserved -= subq.estimated_tokens
                    raise
                except Exception as exc:
                    async with lock:
                        reserved -= subq.estimated_tokens
                    failed[subq.question_id] = f"{type(exc).__name__}: {exc}"
                    return

                async with lock:
                    reserved -= subq.estimated_tokens
                    spent += actual
                    covered.append(subq.question_id)
                scratchpad.add_worker_output(out)

        await asyncio.gather(*(_dispatch(subq) for _, subq in ordered))

        covered.sort(key=lambda qid: rank_map[qid])
        skipped.sort(key=lambda qid: rank_map[qid])
        outputs, docs_by_id = scratchpad.snapshot()
        outputs.sort(key=lambda o: rank_map.get(o.question_id, 10**9))

        drafted = self.synthesizer.draft_claims(topic, outputs)
        verified_claims: list[str] = []
        rejected_claims: list[CitationViolation] = []
        cited_docs: dict[str, SourceDocument] = {}

        for claim, cite_ids in drafted:
            violations = verify_claim_citations(claim, cite_ids, docs_by_id)
            if violations:
                rejected_claims.extend(violations)
                continue
            tags = " ".join(f"[{cid}]" for cid in cite_ids)
            verified_claims.append(f"{claim} {tags}".strip())
            for cid in cite_ids:
                cited_docs[cid] = docs_by_id[cid]

        if not covered and failed:
            status: Literal["complete", "degraded", "failed"] = "failed"
        elif failed or skipped or rejected_claims:
            status = "degraded"
        else:
            status = "complete"

        md_lines = [f"# Research Report: {topic}", f"**Status:** {status}", "", "## Findings"]
        for vc in verified_claims:
            md_lines.append(f"- {vc}")
        if cited_docs:
            md_lines.extend(["", "## Sources"])
            for cid in sorted(cited_docs):
                d = cited_docs[cid]
                md_lines.append(f"- [{cid}] {d.title} ({d.url or 'local'})")

        return ResearchReport(
            status=status,
            topic=topic,
            verified_claims=verified_claims,
            rejected_claims=rejected_claims,
            citations_by_doc_id=cited_docs,
            covered_questions=covered,
            skipped_for_budget=skipped,
            failed_questions=failed,
            tokens_spent=spent,
            remaining_budget=self.total_token_budget - spent,
            rendered_markdown="\n".join(md_lines),
        )
