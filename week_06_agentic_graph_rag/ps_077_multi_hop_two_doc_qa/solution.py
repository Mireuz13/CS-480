"""#77 — Multi-Hop Two-Document Question Answering reference solution."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class HopDocument:
    """Document retrieved during one retrieval hop."""

    doc_id: str
    text: str
    score: float


@dataclass(frozen=True, slots=True)
class BridgePlan:
    """Bridge extraction produced after reading Hop-1 documents."""

    bridge_entity: str
    followup_query: str


@dataclass(frozen=True, slots=True)
class MultiHopSynthesis:
    """Grounded multi-document answer synthesized after multi-hop retrieval."""

    answer: str
    cited_doc_ids: tuple[str, ...]
    abstained: bool = False


class HopRetrieverProtocol(Protocol):
    """Protocol for offline/live document retrieval per hop."""

    def search(self, query: str, top_k: int) -> Sequence[HopDocument]:
        """Return up to ``top_k`` HopDocument hits."""
        ...


class MultiHopReasonerProtocol(Protocol):
    """Protocol for bridge extraction and two-doc answer synthesis."""

    def extract_bridge(self, question: str, hop1_docs: Sequence[HopDocument]) -> BridgePlan | None:
        """Extract intermediate bridge entity and Hop-2 follow-up query, or None if absent."""
        ...

    def synthesize(
        self, question: str, all_docs: Sequence[HopDocument]
    ) -> MultiHopSynthesis:
        """Produce grounded synthesis citing evidence across retrieved docs."""
        ...


@dataclass(frozen=True, slots=True)
class MultiHopResult:
    """Full audit record of the two-hop QA run."""

    question: str
    hop1_doc_ids: tuple[str, ...]
    hop2_query: str | None
    hop2_doc_ids: tuple[str, ...]
    bridge_entity: str | None
    answer: str
    cited_doc_ids: tuple[str, ...]
    abstained: bool
    abstain_reason: str | None = None


def _norm(s: str) -> str:
    return " ".join(s.strip().lower().split())


def run_two_hop_qa(
    question: str,
    retriever: HopRetrieverProtocol,
    reasoner: MultiHopReasonerProtocol,
    *,
    top_k_per_hop: int = 3,
    min_distinct_docs: int = 2,
    abstention_message: str = "No hay evidencia suficiente en múltiples documentos para responder.",
) -> MultiHopResult:
    """Execute bounded Hop-1 -> Bridge -> Hop-2 QA requiring multi-document grounding."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must not be empty")
    if isinstance(top_k_per_hop, bool) or top_k_per_hop <= 0:
        raise ValueError("top_k_per_hop must be positive int")
    if isinstance(min_distinct_docs, bool) or min_distinct_docs <= 0:
        raise ValueError("min_distinct_docs must be positive int")

    cleaned_q = question.strip()
    hop1_docs = list(retriever.search(cleaned_q, top_k_per_hop))
    hop1_ids = tuple(d.doc_id for d in hop1_docs)
    if not hop1_docs:
        return MultiHopResult(
            question=cleaned_q,
            hop1_doc_ids=(),
            hop2_query=None,
            hop2_doc_ids=(),
            bridge_entity=None,
            answer=abstention_message,
            cited_doc_ids=(),
            abstained=True,
            abstain_reason="hop1_empty",
        )

    plan = reasoner.extract_bridge(cleaned_q, hop1_docs)
    if plan is None or not plan.followup_query.strip():
        return MultiHopResult(
            question=cleaned_q,
            hop1_doc_ids=hop1_ids,
            hop2_query=None,
            hop2_doc_ids=(),
            bridge_entity=plan.bridge_entity if plan else None,
            answer=abstention_message,
            cited_doc_ids=(),
            abstained=True,
            abstain_reason="no_bridge_found",
        )

    hop2_q = plan.followup_query.strip()
    if _norm(hop2_q) == _norm(cleaned_q):
        return MultiHopResult(
            question=cleaned_q,
            hop1_doc_ids=hop1_ids,
            hop2_query=hop2_q,
            hop2_doc_ids=(),
            bridge_entity=plan.bridge_entity.strip(),
            answer=abstention_message,
            cited_doc_ids=(),
            abstained=True,
            abstain_reason="duplicate_hop2_query_blocked",
        )

    hop2_docs = list(retriever.search(hop2_q, top_k_per_hop))
    hop2_ids = tuple(d.doc_id for d in hop2_docs)

    merged: dict[str, HopDocument] = {}
    for doc in hop1_docs + hop2_docs:
        prev = merged.get(doc.doc_id)
        if prev is None or doc.score > prev.score:
            merged[doc.doc_id] = doc

    if len(merged) < min_distinct_docs:
        return MultiHopResult(
            question=cleaned_q,
            hop1_doc_ids=hop1_ids,
            hop2_query=hop2_q,
            hop2_doc_ids=hop2_ids,
            bridge_entity=plan.bridge_entity.strip(),
            answer=abstention_message,
            cited_doc_ids=(),
            abstained=True,
            abstain_reason="insufficient_distinct_docs",
        )

    synthesis = reasoner.synthesize(cleaned_q, list(merged.values()))
    cited = tuple(dict.fromkeys(synthesis.cited_doc_ids))
    valid_ids = set(merged.keys())
    if synthesis.abstained or not cited or any(cid not in valid_ids for cid in cited):
        reason = "phantom_or_missing_citation" if not synthesis.abstained else "model_abstained"
        return MultiHopResult(
            question=cleaned_q,
            hop1_doc_ids=hop1_ids,
            hop2_query=hop2_q,
            hop2_doc_ids=hop2_ids,
            bridge_entity=plan.bridge_entity.strip(),
            answer=abstention_message,
            cited_doc_ids=(),
            abstained=True,
            abstain_reason=reason,
        )

    if len(cited) < min_distinct_docs:
        return MultiHopResult(
            question=cleaned_q,
            hop1_doc_ids=hop1_ids,
            hop2_query=hop2_q,
            hop2_doc_ids=hop2_ids,
            bridge_entity=plan.bridge_entity.strip(),
            answer=abstention_message,
            cited_doc_ids=(),
            abstained=True,
            abstain_reason="single_doc_citation_only",
        )

    return MultiHopResult(
        question=cleaned_q,
        hop1_doc_ids=hop1_ids,
        hop2_query=hop2_q,
        hop2_doc_ids=hop2_ids,
        bridge_entity=plan.bridge_entity.strip(),
        answer=synthesis.answer.strip(),
        cited_doc_ids=cited,
        abstained=False,
        abstain_reason=None,
    )
