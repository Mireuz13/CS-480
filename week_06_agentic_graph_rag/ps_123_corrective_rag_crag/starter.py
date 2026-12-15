"""#123 — Corrective Retrieval-Augmented Generation (CRAG)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

CRAGVerdict = Literal["correct", "ambiguous", "incorrect"]


@dataclass(frozen=True, slots=True)
class RetrievedPassage:
    """Initial local document candidate."""

    doc_id: str
    text: str


@dataclass(frozen=True, slots=True)
class KnowledgeStrip:
    """Refined atomic text strip kept in final context."""

    source_id: str
    origin: Literal["local", "external"]
    text: str
    relevance_score: float


class RetrievalEvaluatorProtocol(Protocol):
    """Protocol grading retrieved passages and individual atomic strips."""

    def score_passage(self, query: str, passage: RetrievedPassage) -> float:
        """Return relevance score in [0.0, 1.0]."""
        ...

    def score_strip(self, query: str, strip_text: str) -> float:
        """Return atomic strip relevance score in [0.0, 1.0]."""
        ...


class ExternalWebFallbackProtocol(Protocol):
    """Protocol for rewriting query and fetching external fallback passages."""

    def rewrite_query(self, query: str) -> str:
        """Rewrite query optimized for external web/knowledge lookup."""
        ...

    def search_external(self, rewritten_query: str) -> Sequence[RetrievedPassage]:
        """Return external fallback passages."""
        ...


@dataclass(frozen=True, slots=True)
class CRAGOutput:
    """Result of CRAG grading, purging, external correction, and recomposition."""

    verdict: CRAGVerdict
    used_local_docs: bool
    used_external_search: bool
    rewritten_query: str | None
    kept_strips: tuple[KnowledgeStrip, ...]
    recomposed_context: str


def grade_retrieval(
    passage_scores: Sequence[float],
    *,
    upper_threshold: float = 0.70,
    lower_threshold: float = 0.30,
) -> CRAGVerdict:
    """Classify retrieval batch into 'correct', 'ambiguous', or 'incorrect'."""
    raise NotImplementedError("Implement CRAG 3-way threshold grading.")


def split_into_strips(text: str) -> list[str]:
    """Decompose a passage into clean atomic sentence/line strips."""
    raise NotImplementedError("Implement knowledge strip decomposition.")


def run_crag(
    query: str,
    local_passages: Sequence[RetrievedPassage],
    evaluator: RetrievalEvaluatorProtocol,
    external_fallback: ExternalWebFallbackProtocol,
    *,
    upper_threshold: float = 0.70,
    lower_threshold: float = 0.30,
    strip_threshold: float = 0.50,
) -> CRAGOutput:
    """Execute CRAG grading, knowledge refinement, and corrective external fallback."""
    raise NotImplementedError("Implement full Corrective RAG pipeline.")
