"""#77 — Multi-Hop Two-Document Question Answering."""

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
    raise NotImplementedError("Implement bounded two-hop retrieval and synthesis.")
