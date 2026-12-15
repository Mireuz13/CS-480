"""MP4B (Proyecto 07): Vectorless Structural RAG System on Jev."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class JevDocument:
    """Structured Markdown document ingested into the Vectorless Jev store."""

    doc_id: str
    markdown: str
    tenant: str = "public"
    category: str = "general"


@dataclass(frozen=True, slots=True)
class HierarchicalSection:
    """Single structural section parsed from heading hierarchy."""

    section_id: str
    doc_id: str
    parent_section_id: str | None
    title: str
    section_path: tuple[str, ...]
    level: int
    body: str
    tenant: str
    category: str
    token_count: int


@dataclass(frozen=True, slots=True)
class StructuralHit:
    """Scored section returned by the Vectorless structural index."""

    section: HierarchicalSection
    score: float
    body_bm25: float
    heading_boost: float


@dataclass(frozen=True, slots=True)
class VectorlessDraft:
    """Draft response returned by the Jev answer model."""

    answer: str
    cited_section_ids: tuple[str, ...]
    followup_query: str | None = None
    abstained: bool = False


class VectorlessAnswerModelProtocol(Protocol):
    """Protocol for offline/live structural cross-reference follow-up and synthesis."""

    def suggest_followup(
        self, query: str, initial_hits: Sequence[StructuralHit]
    ) -> str | None:
        """Return optional structural cross-reference query for Hop-2 lookup, or None."""
        ...

    def synthesize(
        self, query: str, context_sections: Sequence[HierarchicalSection]
    ) -> VectorlessDraft:
        """Synthesize grounded answer citing retrieved section_id references."""
        ...


@dataclass(frozen=True, slots=True)
class VectorlessRAGResult:
    """Verified end-to-end result of the Vectorless RAG query."""

    query: str
    abstained: bool
    answer: str
    cited_section_ids: tuple[str, ...]
    selected_section_ids: tuple[str, ...]
    hops_executed: int
    total_context_tokens: int


def tokenize_technical(text: str) -> list[str]:
    """Tokenize preserving underscores and technical identifiers in lowercase."""
    raise NotImplementedError("Stage 2: Implement technical tokenizer.")


def parse_hierarchical_sections(
    doc: JevDocument,
    *,
    chars_per_token: int = 4,
) -> list[HierarchicalSection]:
    """Parse Markdown into HierarchicalSection nodes ignoring `#` inside fenced code blocks."""
    raise NotImplementedError("Stage 1: Implement fenced-code-safe Markdown section parser.")


class VectorlessIndex:
    """Vector-free pre-filtered BM25 + section-hierarchy index."""

    def __init__(self, sections: Sequence[HierarchicalSection]) -> None:
        """Index parsed sections into structural corpus."""
        raise NotImplementedError("Stage 2: Implement VectorlessIndex initialization.")

    def search(
        self,
        query: str,
        *,
        tenant: str,
        category: str | None = None,
        top_k: int = 4,
        heading_weight: float = 2.0,
    ) -> list[StructuralHit]:
        """Pre-filter by tenant/category and rank via body BM25 + heading/path boost."""
        raise NotImplementedError("Stage 2: Implement structural BM25 + heading boost search.")


def assemble_budgeted_context(
    hits: Sequence[StructuralHit],
    *,
    max_tokens: int = 600,
) -> list[HierarchicalSection]:
    """Deduplicate sections preserving rank order within strict max_tokens budget."""
    raise NotImplementedError("Stage 3: Implement budgeted structural context assembly.")


def run_vectorless_rag(
    query: str,
    index: VectorlessIndex,
    model: VectorlessAnswerModelProtocol,
    *,
    tenant: str,
    category: str | None = None,
    top_k: int = 3,
    max_context_tokens: int = 600,
    abstention_message: str = "No se encontró documentación verificable en la estructura Jev para responder.",
) -> VectorlessRAGResult:
    """Execute 1-to-2 hop vectorless retrieval, context assembly, and citation validation."""
    raise NotImplementedError("Stage 4: Implement full Vectorless RAG pipeline.")
