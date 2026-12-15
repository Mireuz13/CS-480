from __future__ import annotations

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

    def add_worker_output(self, output: WorkerResearchOutput) -> None:
        """Safely record worker output and deduplicate source documents by doc_id."""
        raise NotImplementedError("Implement thread/async-safe scratchpad storage.")

    def snapshot(self) -> tuple[list[WorkerResearchOutput], dict[str, SourceDocument]]:
        """Return immutable snapshots of findings and registered documents."""
        raise NotImplementedError("Implement safe snapshot getter.")


def verify_claim_citations(
    claim: str,
    cited_doc_ids: Sequence[str],
    docs_by_id: dict[str, SourceDocument],
    *,
    min_keyword_overlap: int = 1,
) -> list[CitationViolation]:
    """Validate that cited_doc_ids are non-empty, registered, and topically aligned with claim."""
    raise NotImplementedError("Implement citation verification gate rejecting fabricated sources.")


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
        self.planner = planner
        self.worker = worker
        self.synthesizer = synthesizer
        self.total_token_budget = total_token_budget
        self.max_concurrency = max_concurrency
        self.per_worker_timeout = per_worker_timeout

    async def run(self, topic: str) -> ResearchReport:
        """Plan, budget-execute workers, merge findings, verify citations, and render report."""
        raise NotImplementedError("Implement full cited multi-agent research orchestrator.")
