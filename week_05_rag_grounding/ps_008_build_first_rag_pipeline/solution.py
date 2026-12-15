"""#08 — Bounded Agentic RAG Pipeline reference solution."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol

TerminationReason = Literal[
    "answered_grounded",
    "abstained_no_evidence",
    "abstained_model_choice",
    "invalid_citations_exhausted",
]

_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_DOC_ID_TOKEN_RE = re.compile(r"[A-Za-z0-9_.:-]+")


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


def _validate_positive_int(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer, got {value!r}")


def reorder_lost_in_middle(chunks: Sequence[RetrievedChunk]) -> list[RetrievedChunk]:
    """Place highest-scoring chunks at start and end to mitigate Lost-in-the-Middle."""
    if not chunks:
        return []
    ranked = sorted(chunks, key=lambda c: (-c.score, c.doc_id))
    left: list[RetrievedChunk] = []
    right: list[RetrievedChunk] = []
    for idx, chunk in enumerate(ranked):
        if idx % 2 == 0:
            left.append(chunk)
        else:
            right.append(chunk)
    right.reverse()
    return left + right


def extract_cited_doc_ids(text: str) -> list[str]:
    """Extract unique cited document IDs from [doc_1] or [doc_1, doc_2] brackets."""
    seen: set[str] = set()
    ordered: list[str] = []
    for group in _BRACKET_RE.findall(text):
        for raw_part in group.split(","):
            candidate = raw_part.strip()
            if not candidate:
                continue
            if _DOC_ID_TOKEN_RE.fullmatch(candidate) and candidate not in seen:
                seen.add(candidate)
                ordered.append(candidate)
    return ordered


def _merge_chunks(
    existing: dict[str, RetrievedChunk],
    incoming: Sequence[RetrievedChunk],
) -> tuple[str, ...]:
    added_or_seen: list[str] = []
    for chunk in incoming:
        added_or_seen.append(chunk.doc_id)
        prev = existing.get(chunk.doc_id)
        if prev is None or chunk.score > prev.score:
            existing[chunk.doc_id] = chunk
    return tuple(added_or_seen)


def run_rag_agent_loop(
    user_query: str,
    retriever: RetrieverProtocol,
    model: RAGModelProtocol,
    *,
    top_k: int = 4,
    max_steps: int = 3,
) -> RAGPipelineResult:
    """Run a bounded agentic RAG loop with U-shaped ordering and citation validation."""
    if not isinstance(user_query, str) or not user_query.strip():
        raise ValueError("user_query must be a non-empty string")
    _validate_positive_int(top_k, "top_k")
    _validate_positive_int(max_steps, "max_steps")

    cleaned_query = user_query.strip()
    evidence_by_id: dict[str, RetrievedChunk] = {}
    history: list[str] = []
    trace: list[AgentStepLog] = []

    # Initial mandatory retrieval before first model judgment.
    initial_hits = retriever.retrieve(cleaned_query, top_k)
    init_ids = _merge_chunks(evidence_by_id, initial_hits)
    trace.append(
        AgentStepLog(
            step_index=0,
            action="initial_retrieve",
            query_used=cleaned_query,
            retrieved_ids=init_ids,
            note=f"Retrieved {len(init_ids)} initial candidates",
        )
    )

    last_invalid_reason = "No grounded answer produced within step budget."
    for step_idx in range(1, max_steps + 1):
        ordered_ctx = reorder_lost_in_middle(list(evidence_by_id.values()))
        draft = model.step(cleaned_query, ordered_ctx, tuple(history))

        if draft.action == "search":
            sub_query = (draft.query or "").strip()
            if not sub_query:
                history.append("search action rejected: empty query")
                trace.append(
                    AgentStepLog(
                        step_index=step_idx,
                        action="search",
                        query_used=None,
                        retrieved_ids=(),
                        note="Empty follow-up query rejected",
                    )
                )
                continue
            more_hits = retriever.retrieve(sub_query, top_k)
            new_ids = _merge_chunks(evidence_by_id, more_hits)
            history.append(f"searched {sub_query!r} -> got {list(new_ids)}")
            trace.append(
                AgentStepLog(
                    step_index=step_idx,
                    action="search",
                    query_used=sub_query,
                    retrieved_ids=new_ids,
                    note=f"Pool size is now {len(evidence_by_id)}",
                )
            )
            continue

        if draft.action == "abstain":
            reason_text = draft.reason.strip() or "Insufficient retrieved evidence."
            trace.append(
                AgentStepLog(
                    step_index=step_idx,
                    action="abstain",
                    query_used=None,
                    retrieved_ids=(),
                    note=reason_text,
                )
            )
            term: TerminationReason = (
                "abstained_no_evidence" if not evidence_by_id else "abstained_model_choice"
            )
            return RAGPipelineResult(
                user_query=cleaned_query,
                answer=draft.answer.strip() or f"No tengo evidencia suficiente para responder: {reason_text}",
                abstained=True,
                citations_used=(),
                context_doc_ids=tuple(c.doc_id for c in ordered_ctx),
                steps_taken=step_idx,
                terminated_reason=term,
                trace=tuple(trace),
            )

        if draft.action == "answer":
            answer_text = draft.answer.strip()
            cited = extract_cited_doc_ids(answer_text)
            valid_ids = set(evidence_by_id.keys())
            phantom_ids = [cid for cid in cited if cid not in valid_ids]

            if not evidence_by_id:
                last_invalid_reason = "Cannot emit factual answer when zero documents were retrieved."
                history.append(last_invalid_reason)
                trace.append(
                    AgentStepLog(
                        step_index=step_idx,
                        action="answer_rejected",
                        query_used=None,
                        retrieved_ids=(),
                        note=last_invalid_reason,
                    )
                )
                continue

            if not answer_text or not cited:
                last_invalid_reason = "Factual answer rejected: missing explicit [doc_id] citations."
                history.append(last_invalid_reason)
                trace.append(
                    AgentStepLog(
                        step_index=step_idx,
                        action="answer_rejected",
                        query_used=None,
                        retrieved_ids=(),
                        note=last_invalid_reason,
                    )
                )
                continue

            if phantom_ids:
                last_invalid_reason = (
                    f"Answer rejected due to unretrieved phantom citations: {phantom_ids}"
                )
                history.append(last_invalid_reason)
                trace.append(
                    AgentStepLog(
                        step_index=step_idx,
                        action="answer_rejected",
                        query_used=None,
                        retrieved_ids=(),
                        note=last_invalid_reason,
                    )
                )
                continue

            trace.append(
                AgentStepLog(
                    step_index=step_idx,
                    action="answer_accepted",
                    query_used=None,
                    retrieved_ids=tuple(cited),
                    note="Grounded answer verified against retrieved context",
                )
            )
            return RAGPipelineResult(
                user_query=cleaned_query,
                answer=answer_text,
                abstained=False,
                citations_used=tuple(cited),
                context_doc_ids=tuple(c.doc_id for c in ordered_ctx),
                steps_taken=step_idx,
                terminated_reason="answered_grounded",
                trace=tuple(trace),
            )

        raise ValueError(f"Unsupported AgentDraft action: {draft.action!r}")

    final_ctx = reorder_lost_in_middle(list(evidence_by_id.values()))
    term_reason: TerminationReason = (
        "abstained_no_evidence" if not evidence_by_id else "invalid_citations_exhausted"
    )
    return RAGPipelineResult(
        user_query=cleaned_query,
        answer=f"No tengo evidencia suficiente o citas verificables para responder ({last_invalid_reason}).",
        abstained=True,
        citations_used=(),
        context_doc_ids=tuple(c.doc_id for c in final_ctx),
        steps_taken=max_steps,
        terminated_reason=term_reason,
        trace=tuple(trace),
    )
