"""#08 — Bounded Agentic RAG Pipeline with Citation Verification."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol

TerminationReason = Literal[
    "answered_grounded",
    "abstained_no_evidence",
    "abstained_model_choice",
    "invalid_citations_exhausted",
]


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Single document chunk returned by a retriever backend."""

    doc_id: str
    text: str
    score: float
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AgentDraft:
    """Structured step response emitted by the reasoning/answering model."""

    action: Literal["search", "answer", "abstain"]
    query: str | None = None
    answer: str = ""
    reason: str = ""


class RetrieverProtocol(Protocol):
    """Protocol for offline/live chunk retrieval."""

    def retrieve(self, query: str, top_k: int) -> Sequence[RetrievedChunk]:
        """Return up to ``top_k`` ranked RetrievedChunk items for ``query``."""
        ...


class RAGModelProtocol(Protocol):
    """Protocol for the agent loop decision/answering model."""

    def step(
        self,
        user_query: str,
        ordered_context: Sequence[RetrievedChunk],
        history: Sequence[str],
    ) -> AgentDraft:
        """Choose next action (search, answer, or abstain) given current context."""
        ...


@dataclass(frozen=True, slots=True)
class AgentStepLog:
    """Trace record of one agent loop iteration."""

    step_index: int
    action: str
    query_used: str | None
    retrieved_ids: tuple[str, ...]
    note: str


@dataclass(frozen=True, slots=True)
class RAGPipelineResult:
    """Final verified output and audit trace from the agentic RAG loop."""

    user_query: str
    answer: str
    abstained: bool
    citations_used: tuple[str, ...]
    context_doc_ids: tuple[str, ...]
    steps_taken: int
    terminated_reason: TerminationReason
    trace: tuple[AgentStepLog, ...]


def reorder_lost_in_middle(chunks: Sequence[RetrievedChunk]) -> list[RetrievedChunk]:
    """Place highest-scoring chunks at start and end to mitigate Lost-in-the-Middle."""
    raise NotImplementedError("Implement Lost-in-the-Middle U-shaped edge placement.")


def extract_cited_doc_ids(text: str) -> list[str]:
    """Extract unique cited document IDs from [doc_1] or [doc_1, doc_2] brackets."""
    raise NotImplementedError("Implement citation ID extractor.")


def run_rag_agent_loop(
    user_query: str,
    retriever: RetrieverProtocol,
    model: RAGModelProtocol,
    *,
    top_k: int = 4,
    max_steps: int = 3,
) -> RAGPipelineResult:
    """Run a bounded agentic RAG loop with U-shaped ordering and citation validation."""
    raise NotImplementedError("Implement bounded agentic RAG loop.")
